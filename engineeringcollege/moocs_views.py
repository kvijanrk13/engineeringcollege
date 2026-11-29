from urllib.parse import urlencode
import json
import logging

from django.contrib.auth import logout
from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

from dashboard.models import MoocsVisitor, MoocsExamResult
from .moocs_formulas import build_formula_payload, formula_totals


logger = logging.getLogger(__name__)

# MOOCS-specific rate limits (per IP)
MOOCS_SAVE_RESULT_RATE_LIMIT = 10      # 10 saves per minute
MOOCS_SCORECARD_API_RATE_LIMIT = 30    # 30 API calls per minute
MOOCS_FORMULAS_RATE_LIMIT = 60         # 60 page loads per minute

# Validation constants
MAX_SET_NUMBER = 10
MAX_TOTAL_QUESTIONS = 200
MAX_MAX_MARKS = 500
MAX_SUBJECT_SCORES_SIZE = 50  # max number of subject entries
MAX_SUBJECT_NAME_LENGTH = 100


def _get_client_ip(request):
    """Extract client IP for rate limiting, respecting proxies."""
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        ip = x_forwarded_for.split(",")[0].strip()
    else:
        ip = request.META.get("REMOTE_ADDR", "unknown")
    return ip


def _rate_limit(request, key_prefix, limit, window=60):
    """
    Simple IP-based rate limiter using Django cache.
    Returns True if request is allowed, False if rate limited.
    """
    ip = _get_client_ip(request)
    cache_key = f"moocs_ratelimit:{key_prefix}:{ip}"
    count = cache.get(cache_key, 0)
    if count >= limit:
        return False
    cache.set(cache_key, count + 1, timeout=window)
    return True


def _add_security_headers(response):
    """Add security headers to MOOCS responses."""
    response["X-Content-Type-Options"] = "nosniff"
    response["X-Frame-Options"] = "DENY"
    response["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


def _generic_error(message="Request failed", status=400):
    """Generic error response to prevent information leakage."""
    return JsonResponse({"success": False, "error": message}, status=status)


def moocs_exam(request):
    verified = request.session.get("moocs_gmail_verified") is True
    email = request.session.get("moocs_gmail_email", "").strip().lower()
    if verified and email:
        try:
            MoocsVisitor.objects.update_or_create(email=email, defaults={"email": email})
        except Exception:
            logger.exception("Unable to record verified MOOCS visitor")
    login_query = urlencode({"role": "student", "target": "moocs"})
    visitor_count = MoocsVisitor.objects.count()
    has_completed_set_2 = bool(
        verified
        and email
        and MoocsExamResult.objects.filter(email=email, set_number=2).exists()
    )
    response = render(
        request,
        "moocs/index.html",
        {
            "moocs_gmail_verified": verified,
            "moocs_gmail_email": email,
            "moocs_google_login_url": f"{reverse('dashboard:google_login')}?{login_query}",
            "google_signin_enabled": bool(
                getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "")
                and getattr(settings, "GOOGLE_OAUTH_CLIENT_SECRET", "")
            ),
            "moocs_visitor_count": visitor_count,
            "moocs_has_completed_set_2": has_completed_set_2,
        },
    )
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response["Pragma"] = "no-cache"
    return _add_security_headers(response)


@ensure_csrf_cookie
def moocs_payment(request):
    """Payment page - validates redirect target to prevent open redirect."""
    # Only allow redirect to the MOOCS exam page, never to external URLs
    return redirect("moocs")


def moocs_formulas(request):
    """Reference sheet of every formula for GATE, UGC NET and TS SET patterns."""
    # Rate limit page loads
    if not _rate_limit(request, "formulas", MOOCS_FORMULAS_RATE_LIMIT):
        return _generic_error("Too many requests. Please try again later.", status=429)

    verified = request.session.get("moocs_gmail_verified") is True
    email = request.session.get("moocs_gmail_email", "").strip().lower()

    if not verified or not email:
        login_query = urlencode({"role": "student", "target": "moocs"})
        return redirect(f"{reverse('dashboard:google_login')}?{login_query}")

    pattern_count, subject_count, formula_count = formula_totals()

    response = render(
        request,
        "moocs/formulas.html",
        {
            "moocs_gmail_verified": True,
            "moocs_gmail_email": email,
            "moocs_formula_patterns": build_formula_payload(),
            "moocs_pattern_count": pattern_count,
            "moocs_subject_count": subject_count,
            "moocs_formula_count": formula_count,
            "active_pattern": request.GET.get("pattern", "gate"),
        },
    )
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response["Pragma"] = "no-cache"
    return _add_security_headers(response)


def moocs_logout(request):
    logout(request)
    # Clear MOOCS-specific session keys
    request.session.pop("moocs_gmail_verified", None)
    request.session.pop("moocs_gmail_email", None)
    return redirect("moocs")


def _validate_exam_payload(body, session_email):
    """
    Validate and sanitize exam result payload.
    Returns (cleaned_dict, error_response_or_None).
    """
    raw_email = body.get("email")
    if not isinstance(raw_email, str) or not raw_email.strip():
        return None, _generic_error("Email is required", status=400)
    email = raw_email.strip().lower()
    if email != session_email:
        return None, _generic_error("Authentication failed", status=403)

    set_number = body.get("set_number")
    if (
        isinstance(set_number, bool)
        or not isinstance(set_number, int)
        or not 1 <= set_number <= MAX_SET_NUMBER
    ):
        return None, _generic_error("Invalid set number", status=400)

    score = body.get("score", 0)
    correct = body.get("correct", 0)
    incorrect = body.get("incorrect", 0)
    unattempted = body.get("unattempted", 0)
    accuracy = body.get("accuracy", 0.0)
    total_questions = body.get("total_questions", 100)
    max_marks = body.get("max_marks", 200)

    numeric_fields = {
        "score": score,
        "correct": correct,
        "incorrect": incorrect,
        "unattempted": unattempted,
        "total_questions": total_questions,
        "max_marks": max_marks,
    }
    for name, value in numeric_fields.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None, _generic_error(f"Invalid {name}", status=400)
        if value < 0:
            return None, _generic_error(f"Invalid {name}", status=400)

    if total_questions > MAX_TOTAL_QUESTIONS:
        return None, _generic_error("Invalid total questions", status=400)
    if max_marks > MAX_MAX_MARKS:
        return None, _generic_error("Invalid max marks", status=400)
    if score > max_marks:
        return None, _generic_error("Score exceeds max marks", status=400)
    if correct + incorrect + unattempted != total_questions:
        return None, _generic_error("Question count mismatch", status=400)
    if isinstance(accuracy, bool) or not isinstance(accuracy, (int, float)) or accuracy < 0 or accuracy > 100:
        return None, _generic_error("Invalid accuracy", status=400)

    subject_scores = body.get("subject_scores", {})
    if not isinstance(subject_scores, dict):
        return None, _generic_error("Invalid subject scores", status=400)
    if len(subject_scores) > MAX_SUBJECT_SCORES_SIZE:
        return None, _generic_error("Too many subject scores", status=400)

    cleaned_subject_scores = {}
    for subject_name, subject_data in subject_scores.items():
        if not isinstance(subject_name, str) or len(subject_name) > MAX_SUBJECT_NAME_LENGTH:
            return None, _generic_error("Invalid subject name", status=400)
        if not isinstance(subject_data, dict):
            return None, _generic_error("Invalid subject data", status=400)
        for key in ("score", "max_marks", "correct", "incorrect"):
            val = subject_data.get(key, 0)
            if isinstance(val, bool) or not isinstance(val, (int, float)) or val < 0:
                return None, _generic_error(f"Invalid subject {key}", status=400)
        cleaned_subject_scores[subject_name] = subject_data

    return {
        "email": email,
        "set_number": set_number,
        "score": score,
        "correct": correct,
        "incorrect": incorrect,
        "unattempted": unattempted,
        "accuracy": accuracy,
        "total_questions": total_questions,
        "max_marks": max_marks,
        "subject_scores": cleaned_subject_scores,
    }, None


@csrf_protect
@require_http_methods(["POST"])
def moocs_save_result(request):
    """Save exam result for a completed set. Rate limited and CSRF protected."""
    # Rate limit saves per IP
    if not _rate_limit(request, "save_result", MOOCS_SAVE_RESULT_RATE_LIMIT):
        return _generic_error("Too many requests. Please try again later.", status=429)

    verified = request.session.get("moocs_gmail_verified") is True
    session_email = request.session.get("moocs_gmail_email", "").strip().lower()

    if not verified or not session_email:
        return _generic_error("Authentication required", status=403)

    # Validate content type
    content_type = request.content_type or ""
    if "application/json" not in content_type:
        return _generic_error("Content-Type must be application/json", status=400)

    try:
        body = json.loads(request.body)
        if not isinstance(body, dict):
            raise ValueError("Expected a JSON object")
    except (json.JSONDecodeError, ValueError):
        return _generic_error("Invalid request body", status=400)

    cleaned, error = _validate_exam_payload(body, session_email)
    if error:
        return error

    email = cleaned["email"]
    set_number = cleaned["set_number"]

    # Set progression check: Set 3+ requires Set 2 completion
    if set_number >= 3 and not MoocsExamResult.objects.filter(
        email=email, set_number=2
    ).exists():
        return _generic_error("Prerequisite not met", status=403)

    # Save or update the exam result
    result, created = MoocsExamResult.objects.update_or_create(
        email=email,
        set_number=set_number,
        defaults={
            "score": cleaned["score"],
            "correct": cleaned["correct"],
            "incorrect": cleaned["incorrect"],
            "unattempted": cleaned["unattempted"],
            "accuracy": cleaned["accuracy"],
            "total_questions": cleaned["total_questions"],
            "max_marks": cleaned["max_marks"],
            "subject_scores": cleaned["subject_scores"],
        },
    )


    response = JsonResponse({
        "success": True,
        "created": created,
        "set_number": result.set_number,
        "score": result.score,
    })
    return _add_security_headers(response)


def moocs_scorecard(request):
    """Retrieve all completed exam results for the authenticated user."""
    verified = request.session.get("moocs_gmail_verified") is True
    email = request.session.get("moocs_gmail_email", "").strip().lower()

    if not verified or not email:
        login_query = urlencode({"role": "student", "target": "moocs"})
        return redirect(f"{reverse('dashboard:google_login')}?{login_query}")

    results = MoocsExamResult.objects.filter(email=email).order_by('set_number')

    # Prepare data for template
    scorecard_data = []
    for result in results:
        scorecard_data.append({
            'set_number': result.set_number,
            'score': result.score,
            'max_marks': result.max_marks,
            'correct': result.correct,
            'incorrect': result.incorrect,
            'unattempted': result.unattempted,
            'accuracy': result.accuracy,
            'total_questions': result.total_questions,
            'subject_scores': result.subject_scores,
            'completed_at': result.completed_at,
        })

    response = render(request, "moocs/scorecard.html", {
        "moocs_gmail_email": email,
        "moocs_gmail_verified": verified,
        "scorecard_data": scorecard_data,
        "total_sets_completed": len(scorecard_data),
        "average_score": sum(r['score'] for r in scorecard_data) / len(scorecard_data) if scorecard_data else 0,
        "highest_score": max((r['score'] for r in scorecard_data), default=0),
    })
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response["Pragma"] = "no-cache"
    return _add_security_headers(response)


@csrf_protect
@require_http_methods(["GET"])
def moocs_scorecard_api(request):
    """API endpoint to get scorecard data as JSON. CSRF protected, rate limited."""
    # Rate limit API calls per IP
    if not _rate_limit(request, "scorecard_api", MOOCS_SCORECARD_API_RATE_LIMIT):
        return _generic_error("Too many requests. Please try again later.", status=429)

    verified = request.session.get("moocs_gmail_verified") is True
    email = request.session.get("moocs_gmail_email", "").strip().lower()

    if not verified or not email:
        return _generic_error("Authentication required", status=403)

    results = MoocsExamResult.objects.filter(email=email).order_by('set_number')

    scorecard_data = []
    for result in results:
        scorecard_data.append({
            'set_number': result.set_number,
            'score': result.score,
            'max_marks': result.max_marks,
            'correct': result.correct,
            'incorrect': result.incorrect,
            'unattempted': result.unattempted,
            'accuracy': result.accuracy,
            'total_questions': result.total_questions,
            'subject_scores': result.subject_scores,
            'completed_at': result.completed_at.isoformat() if result.completed_at else None,
        })

    response = JsonResponse({
        "success": True,
        "email": email,
        "results": scorecard_data,
        "total_sets_completed": len(scorecard_data),
        "average_score": sum(r['score'] for r in scorecard_data) / len(scorecard_data) if scorecard_data else 0,
        "highest_score": max((r['score'] for r in scorecard_data), default=0),
    })
    return _add_security_headers(response)
