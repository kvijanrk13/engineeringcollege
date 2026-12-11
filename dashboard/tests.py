import io
import json
import hashlib
import os
import tempfile
import zipfile
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError
from django.http import HttpResponse
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from docx import Document
from openpyxl import load_workbook

from dashboard import views as dashboard_views
from dashboard.models import (
    AuditLog, Certificate, CloudinaryUpload, FDP, Faculty, KavachSecureFile, ProjectDownloadPayment,
    ResearchPublication, Student, StudentMentoring, SuspiciousActivity,
)
from dashboard.mentoring_document import create_mentoring_document
from dashboard.evaluation_excel import create_evaluation_workbook
from dashboard.pdf_generation import (
    FACULTY_PDF_TEMPLATE,
    STUDENT_PDF_TEMPLATE,
)

from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen import canvas


def make_test_image_bytes(fmt='JPEG', color=(32, 96, 180)):
    buffer = io.BytesIO()
    Image.new('RGB', (60, 80), color=color).save(buffer, format=fmt)
    return buffer.getvalue()


def make_test_pdf_bytes(label='Test PDF'):
    buffer = io.BytesIO()
    pdf_canvas = canvas.Canvas(buffer)
    pdf_canvas.drawString(72, 720, label)
    pdf_canvas.showPage()
    pdf_canvas.save()
    return buffer.getvalue()


class MentoringTabTests(TestCase):
    def sign_in_student(self, hall_ticket_no, email='student@anurag.ac.in'):
        student = Student.objects.create(
            ht_no=hall_ticket_no,
            student_name='Mentoring Test Student',
            email=email,
        )
        session = self.client.session
        session['mentoring_google_verified'] = True
        session['mentoring_google_email'] = email
        session['mentoring_student_id'] = student.id
        session['google_oauth_email'] = email
        session['student_logged_in'] = True
        session['student_ht_no'] = hall_ticket_no
        session.save()
        return student

    @override_settings(
        ROOT_URLCONF='engineeringcollege.urls',
        SECURE_SSL_REDIRECT=False,
        GOOGLE_OAUTH_CLIENT_ID='test-google-client-id',
        GOOGLE_OAUTH_CLIENT_SECRET='test-google-client-secret',
    )
    def test_mentoring_requires_google_sign_in_on_separate_page(self):
        response = self.client.get(reverse('dashboard:mentoring_tab'))

        self.assertRedirects(
            response,
            reverse('dashboard:mentoring_login'),
            fetch_redirect_response=False,
        )
        login_page = self.client.get(reverse('dashboard:mentoring_login'))
        self.assertEqual(login_page.status_code, 200)
        self.assertContains(login_page, 'Mentoring Sign In')
        self.assertContains(login_page, 'Sign in with Gmail')
        self.assertContains(login_page, '?target=mentoring')
        self.assertContains(login_page, 'any verified college Google account')
        self.assertNotContains(login_page, 'must match your student record')

    @override_settings(
        ROOT_URLCONF='engineeringcollege.urls',
        SECURE_SSL_REDIRECT=False,
        GOOGLE_OAUTH_CLIENT_ID='test-google-client-id',
        GOOGLE_OAUTH_CLIENT_SECRET='test-google-client-secret',
    )
    @patch('dashboard.views.requests.get')
    @patch('dashboard.views.requests.post')
    def test_google_sign_in_matches_verified_college_email_to_student(
        self,
        mock_token_request,
        mock_profile_request,
    ):
        student = Student.objects.create(
            ht_no='22C11A1218',
            student_name='Mentoring Test Student',
            email='student@anurag.ac.in',
        )
        mock_token_request.return_value = Mock(status_code=200)
        mock_token_request.return_value.json.return_value = {
            'access_token': 'test-access-token',
        }
        mock_profile_request.return_value = Mock(status_code=200)
        mock_profile_request.return_value.json.return_value = {
            'email': 'STUDENT@ANURAG.AC.IN',
            'email_verified': True,
            'name': student.student_name,
        }

        login_response = self.client.get(
            reverse('dashboard:google_login'),
            {'target': 'mentoring'},
        )
        oauth_state = parse_qs(urlparse(login_response['Location']).query)['state'][0]
        callback_response = self.client.get(
            reverse('dashboard:google_callback'),
            {'state': oauth_state, 'code': 'test-code'},
        )

        self.assertRedirects(
            callback_response,
            reverse('dashboard:mentoring_tab'),
            fetch_redirect_response=False,
        )
        self.assertEqual(self.client.session['mentoring_student_id'], student.id)
        self.assertTrue(self.client.session['mentoring_google_verified'])
        self.assertEqual(
            self.client.session['mentoring_google_email'],
            'student@anurag.ac.in',
        )
        mock_profile_request.assert_called_once()

    @override_settings(
        ROOT_URLCONF='engineeringcollege.urls',
        SECURE_SSL_REDIRECT=False,
        GOOGLE_OAUTH_CLIENT_ID='test-google-client-id',
        GOOGLE_OAUTH_CLIENT_SECRET='test-google-client-secret',
    )
    @patch('dashboard.views.requests.get')
    @patch('dashboard.views.requests.post')
    def test_google_sign_in_rejects_non_college_email(
        self,
        mock_token_request,
        mock_profile_request,
    ):
        mock_token_request.return_value = Mock(status_code=200)
        mock_token_request.return_value.json.return_value = {
            'access_token': 'test-access-token',
        }
        mock_profile_request.return_value = Mock(status_code=200)
        mock_profile_request.return_value.json.return_value = {
            'email': 'student@gmail.com',
            'email_verified': True,
            'name': 'Non College Student',
        }
        login_response = self.client.get(
            reverse('dashboard:google_login'),
            {'target': 'mentoring'},
        )
        oauth_state = parse_qs(urlparse(login_response['Location']).query)['state'][0]

        callback_response = self.client.get(
            reverse('dashboard:google_callback'),
            {'state': oauth_state, 'code': 'test-code'},
        )

        self.assertRedirects(
            callback_response,
            reverse('dashboard:mentoring_login'),
            fetch_redirect_response=False,
        )
        self.assertFalse(self.client.session.get('mentoring_google_verified', False))

    @override_settings(
        ROOT_URLCONF='engineeringcollege.urls',
        SECURE_SSL_REDIRECT=False,
    )
    def test_mentoring_header_shows_gmail_login_and_logout_actions(self):
        self.sign_in_student('22C11A1218')
        session = self.client.session
        session['unrelated_session_value'] = 'preserved'
        session.save()

        mentoring_form = self.client.get(reverse('dashboard:mentoring_tab'))
        self.assertEqual(mentoring_form.status_code, 200)
        navbar = mentoring_form.content.decode().split('<nav ', 1)[1].split('</nav>', 1)[0]
        self.assertIn('Logout', navbar)
        self.assertIn(reverse('dashboard:mentoring_logout'), navbar)
        self.assertNotIn('Login</a>', navbar)
        for hidden_label in (
            'Dashboard',
            'Faculty',
            'Students',
            'Syllabus',
            'Gallery',
            'Exam Branch',
            'NBA',
            'NAAC',
        ):
            self.assertNotIn(hidden_label, navbar)

        logout_response = self.client.post(reverse('dashboard:mentoring_logout'))
        self.assertRedirects(
            logout_response,
            reverse('dashboard:mentoring_login'),
            fetch_redirect_response=False,
        )
        self.assertFalse(self.client.session.get('mentoring_google_verified', False))
        self.assertNotIn('mentoring_google_email', self.client.session)
        self.assertNotIn('mentoring_student_id', self.client.session)
        self.assertEqual(self.client.session['unrelated_session_value'], 'preserved')
        self.assertTrue(self.client.session.get('student_logged_in'))

    @override_settings(
        ROOT_URLCONF='engineeringcollege.urls',
        SECURE_SSL_REDIRECT=False,
        GOOGLE_OAUTH_CLIENT_ID='test-google-client-id',
        GOOGLE_OAUTH_CLIENT_SECRET='test-google-client-secret',
    )
    @patch('dashboard.views.requests.get')
    @patch('dashboard.views.requests.post')
    def test_google_sign_in_rejects_unverified_email_but_allows_unmatched_college_email(
        self,
        mock_token_request,
        mock_profile_request,
    ):
        mock_token_request.return_value = Mock(status_code=200)
        mock_token_request.return_value.json.return_value = {
            'access_token': 'test-access-token',
        }
        mock_profile_request.return_value = Mock(status_code=200)
        cases = (
            ('unverified@anurag.ac.in', False, False),
            ('not-registered@anurag.ac.in', True, True),
        )

        for email, email_verified, should_sign_in in cases:
            mock_profile_request.return_value.json.return_value = {
                'email': email,
                'email_verified': email_verified,
                'name': 'Mentoring Test Student',
            }
            login_response = self.client.get(
                reverse('dashboard:google_login'),
                {'target': 'mentoring'},
            )
            oauth_state = parse_qs(urlparse(login_response['Location']).query)['state'][0]

            callback_response = self.client.get(
                reverse('dashboard:google_callback'),
                {'state': oauth_state, 'code': 'test-code'},
            )

            expected_url = (
                reverse('dashboard:mentoring_tab')
                if should_sign_in
                else reverse('dashboard:mentoring_login')
            )
            self.assertRedirects(
                callback_response,
                expected_url,
                fetch_redirect_response=False,
            )
            self.assertEqual(
                self.client.session.get('mentoring_google_verified', False),
                should_sign_in,
            )
            if should_sign_in:
                self.assertIsNone(self.client.session.get('mentoring_student_id'))
                mentoring_form = self.client.get(reverse('dashboard:mentoring_tab'))
                self.assertEqual(mentoring_form.status_code, 200)
                self.assertTrue(mentoring_form.context['is_mentoring_page'])
                self.assertContains(mentoring_form, 'Hall Ticket Number')
                rendered_html = mentoring_form.content.decode()
                navbar = rendered_html.split('<nav ', 1)[1].split('</nav>', 1)[0]
                self.assertEqual(navbar.count('class="nav-link'), 1)
                self.assertIn(reverse('dashboard:mentoring_logout'), navbar)
                self.assertIn('Logout', navbar)
                for hidden_label in (
                    'Engineering College',
                    'ENGINEERING COLLEGE - INFORMATION TECHNOLOGY',
                    'Dashboard',
                    'Faculty',
                    'Students',
                    'Syllabus',
                    'Gallery',
                    'Exam Branch',
                    'NBA',
                    'NAAC',
                ):
                    self.assertNotIn(hidden_label, navbar)
            Student.objects.all().delete()

    @override_settings(
        ROOT_URLCONF='engineeringcollege.urls',
        SECURE_SSL_REDIRECT=False,
    )
    @patch('dashboard.views.record_cloudinary_upload')
    @patch('dashboard.views.cloudinary.uploader.upload')
    @patch('dashboard.views.create_mentoring_document', return_value=b'test document')
    @patch('dashboard.views.is_cloudinary_configured', return_value=True)
    def test_cloudinary_mentoring_document_uses_hall_ticket_as_filename(
        self,
        _mock_cloudinary_configured,
        _mock_create_document,
        mock_upload,
        _mock_record_upload,
    ):
        mock_upload.return_value = {
            'public_id': 'student_mentorship_documents/24C11A1201/24C11A1201.docx',
            'secure_url': 'https://res.cloudinary.com/test/raw/upload/24C11A1201.docx',
            'resource_type': 'raw',
        }
        post_data = {
            'ht_no': '24c11a1201',
            'readmitted_student': 'No',
            'lateral_entry_student': 'No',
            'branch': 'IT',
            'admission_year': '2024',
            'regulation': 'R22',
            'info_student_name': 'Test Student',
            'father_name': 'Test Father',
            'mother_name': 'Test Mother',
            'address': 'Test Address',
            'permanent_address': 'Test Address',
            'communication_address': 'Test Address',
            'gender': 'Male',
            'blood_group': 'O+',
            'allergies': 'None',
            'student_mobile': '9876543210',
            'parent_mobile': '9876543211',
            'student_email': 'student@anurag.ac.in',
            'parent_email': 'parent@example.com',
            'ssc_school_name': 'Test School',
            'ssc_place': 'Test Place',
            'ssc_board': 'State Board',
            'ssc_percentage': '90',
            'inter_college_name': 'Test College',
            'inter_place': 'Test Place',
            'inter_board': 'State Board',
            'inter_percentage': '90',
            'student_photo': SimpleUploadedFile(
                'student-photo.jpg',
                make_test_image_bytes(),
                content_type='image/jpeg',
            ),
        }
        for semester_number in range(1, 9):
            post_data[f'sgpa_sem{semester_number}'] = '8'
            post_data[f'cgpa_sem{semester_number}'] = '8'
            post_data[f'sem{semester_number}_attendance'] = '85.5'

        self.sign_in_student('24C11A1201')
        form_response = self.client.get(reverse('dashboard:mentoring_tab'))
        self.assertEqual(form_response.status_code, 200)
        self.assertEqual(form_response.content.count(b'data-numeric-only="true"'), 24)
        self.assertContains(form_response, 'autocomplete="email" required')
        self.assertContains(form_response, 'Upload a student photo.')
        self.assertContains(form_response, 'Enter a valid student email address ending in @anurag.ac.in.')
        for semester_number in range(1, 9):
            self.assertContains(
                form_response,
                f'name="sem{semester_number}_attendance"',
            )
            self.assertContains(
                form_response,
                f'name="sem{semester_number}_academic_year"',
            )
        for academic_year in (
            '2022-2023',
            '2023-2024',
            '2024-2025',
            '2025-2026',
            '2026-2027',
            '2027-2028',
            '2028-2029',
            '2029-2030',
        ):
            self.assertEqual(
                form_response.content.count(f'value="{academic_year}"'.encode()),
                8,
            )

        for field_name in ('sgpa_sem1', 'cgpa_sem1', 'sem1_attendance'):
            invalid_data = post_data.copy()
            invalid_data[field_name] = '8A'
            invalid_data['student_photo'] = SimpleUploadedFile(
                'student-photo.jpg',
                make_test_image_bytes(),
                content_type='image/jpeg',
            )
            invalid_response = self.client.post(
                reverse('dashboard:mentoring_tab'),
                invalid_data,
            )
            self.assertEqual(invalid_response.status_code, 200)
            self.assertContains(invalid_response, 'numbers only')
        invalid_year_data = post_data.copy()
        invalid_year_data['sem1_academic_year'] = '2030-2031'
        invalid_year_data['student_photo'] = SimpleUploadedFile(
            'student-photo.jpg',
            make_test_image_bytes(),
            content_type='image/jpeg',
        )
        invalid_year_response = self.client.post(
            reverse('dashboard:mentoring_tab'),
            invalid_year_data,
        )
        self.assertEqual(invalid_year_response.status_code, 200)
        self.assertContains(invalid_year_response, 'Select an academic year from the provided list')
        self.assertFalse(mock_upload.called)

        missing_photo_data = post_data.copy()
        missing_photo_data.pop('student_photo')
        missing_photo_response = self.client.post(
            reverse('dashboard:mentoring_tab'),
            missing_photo_data,
        )
        self.assertEqual(missing_photo_response.status_code, 200)
        self.assertContains(missing_photo_response, 'upload a student photo')
        self.assertContains(missing_photo_response, 'Student Photo')

        missing_email_data = post_data.copy()
        missing_email_data['student_email'] = ''
        missing_email_data['student_photo'] = SimpleUploadedFile(
            'student-photo.jpg',
            make_test_image_bytes(),
            content_type='image/jpeg',
        )
        missing_email_response = self.client.post(
            reverse('dashboard:mentoring_tab'),
            missing_email_data,
        )
        self.assertEqual(missing_email_response.status_code, 200)
        self.assertContains(missing_email_response, 'valid student email address ending in @anurag.ac.in')
        self.assertContains(missing_email_response, 'Student Email ID')

        invalid_email_data = post_data.copy()
        invalid_email_data['student_email'] = 'student@example.com'
        invalid_email_data['student_photo'] = SimpleUploadedFile(
            'student-photo.jpg',
            make_test_image_bytes(),
            content_type='image/jpeg',
        )
        invalid_email_response = self.client.post(
            reverse('dashboard:mentoring_tab'),
            invalid_email_data,
        )
        self.assertEqual(invalid_email_response.status_code, 200)
        self.assertContains(invalid_email_response, 'valid student email address ending in @anurag.ac.in')
        self.assertFalse(mock_upload.called)
        self.assertFalse(StudentMentoring.objects.exists())

        response = self.client.post(reverse('dashboard:mentoring_tab'), post_data)

        self.assertTrue(
            mock_upload.called,
            f"status={response.status_code}, location={response.get('Location')}",
        )
        self.assertEqual(response.status_code, 302)
        saved_mentoring = StudentMentoring.objects.order_by('-created_at').first()
        self.assertEqual(saved_mentoring.semester_data['1']['attendance'], '85.5')
        self.assertEqual(saved_mentoring.semester_data['8']['attendance'], '85.5')
        self.assertTrue(_mock_create_document.call_args.kwargs['photo_bytes'])
        uploaded_file = mock_upload.call_args.args[0]
        self.assertEqual(uploaded_file.name, '24C11A1201.docx')
        self.assertEqual(
            mock_upload.call_args.kwargs['public_id'],
            'student_mentorship_documents/24C11A1201/24C11A1201.docx',
        )

    def test_generated_document_contains_student_identity_table(self):
        mentoring = StudentMentoring(
            branch='IT',
            batch='R22',
            admission_year='2024',
            readmitted_student='No',
            lateral_entry_student='Yes',
            semester_data={
                '1': {'attendance': '84.5'},
                '3': {'attendance': '87', 'academic_year': '2024-2025'},
            },
        )

        document = Document(io.BytesIO(create_mentoring_document(
            None,
            mentoring,
            student_name='Test Student',
            hall_ticket_no='24C11A1201',
        )))
        identity_labels = (
            'Hall Ticket No.',
            'Name of the Student',
            'Program',
            'Branch / Specialization',
        )
        identity_table = next(
            table for table in document._element.xpath('.//w:tbl')
            if tuple(
                ''.join(text.text or '' for text in row.xpath('./w:tc[1]//w:t')).strip()
                for row in table.xpath('./w:tr')
            ) == identity_labels
        )

        self.assertEqual(
            [
                [
                    ''.join(text.text or '' for text in cell.xpath('.//w:t')).strip()
                    for cell in row.xpath('./w:tc')
                ]
                for row in identity_table.xpath('./w:tr')
            ],
            [
                ['Hall Ticket No.', '24C11A1201'],
                ['Name of the Student', 'Test Student'],
                ['Program', 'B.Tech'],
                ['Branch / Specialization', 'IT'],
            ],
        )
        self.assertFalse(document.tables[1].rows[3].cells[0].tables)
        self.assertIn('Re-admitted Student: No', document.tables[1].rows[3].cells[0].text)
        self.assertIn('Lateral Entry Student: Yes', document.tables[1].rows[3].cells[0].text)
        document_text = ' '.join(
            ''.join(
                element.text or ''
                for element in document._element.xpath('.//w:t')
            ).split()
        )
        self.assertIn('SEMESTER ATTENDANCE: 84.5', document_text)
        self.assertIn('SEMESTER ATTENDANCE: 87', document_text)
        self.assertIn('ACADEMIC YEAR: 2024-2025 II B.Tech. FIRST SEMESTER', document_text)

    def test_generated_document_repeats_full_mentoring_form_for_all_semesters(self):
        semester_data = {
            str(number): {
                'mentor_name': f'Mentor {number}',
                'designation': f'Designation {number}',
                'academic_year': (
                    '2022-2023',
                    '2023-2024',
                    '2024-2025',
                    '2025-2026',
                    '2026-2027',
                    '2027-2028',
                    '2028-2029',
                    '2029-2030',
                )[number - 1],
                'start_date': f'2026-0{number}-01',
                'end_date': f'2026-0{number}-28',
                'attendance': str(80 + number),
                'is_hosteller': 'Yes',
                'college_bus': 'No',
                'backlogs': 'No',
                'backlog_courses': f'Courses {number}',
                'support_required': f'Support {number}',
                'slot1_observations': f'Observation 1-{number}',
                'slot1_suggestions': f'Suggestion 1-{number}',
                'slot1_progress': f'Progress 1-{number}',
                'slot2_observations': f'Observation 2-{number}',
                'slot2_suggestions': f'Suggestion 2-{number}',
                'slot2_progress': f'Progress 2-{number}',
                'date_of_mentoring': f'2026-0{number}-15',
                'mentee_sign': f'Mentee {number}',
                'mentor_sign': f'Mentor sign {number}',
                'signature_ac': f'AC {number}',
                'signature_hod': f'HOD {number}',
            }
            for number in range(1, 9)
        }
        mentoring = StudentMentoring(
            batch='R22',
            admission_year='2022',
            semester_data=semester_data,
        )

        document = Document(io.BytesIO(create_mentoring_document(None, mentoring)))
        document_text = ''.join(
            element.text or ''
            for element in document._element.xpath('.//w:t')
        )
        table_texts = [
            ' '.join(cell.text.split())
            for table in document.tables
            for row in table.rows
            for cell in row.cells
        ]

        for academic_year, year_label, semester_label in (
            ('2022-2023', 'I B.Tech', 'FIRST SEMESTER'),
            ('2023-2024', 'I B.Tech', 'SECOND SEMESTER'),
            ('2024-2025', 'II B.Tech', 'FIRST SEMESTER'),
            ('2025-2026', 'II B.Tech', 'SECOND SEMESTER'),
            ('2026-2027', 'III B.Tech', 'FIRST SEMESTER'),
            ('2027-2028', 'III B.Tech', 'SECOND SEMESTER'),
            ('2028-2029', 'IV B.Tech', 'FIRST SEMESTER'),
            ('2029-2030', 'IV B.Tech', 'SECOND SEMESTER'),
        ):
            expected_heading = f'ACADEMIC YEAR: {academic_year} {year_label}. {semester_label}'
            self.assertTrue(
                any(expected_heading in text for text in table_texts),
                expected_heading,
            )
        self.assertEqual(document_text.count('SEMESTER ATTENDANCE'), 8)
        for number in range(1, 9):
            self.assertIn(f'SEMESTER ATTENDANCE: {80 + number}', document_text)
            self.assertIn(f'Observation 1-{number}', document_text)
            self.assertIn(f'HOD {number}', document_text)

    @override_settings(
        ROOT_URLCONF='engineeringcollege.urls',
        SECURE_SSL_REDIRECT=False,
    )
    @patch('dashboard.views.record_cloudinary_upload')
    @patch('dashboard.views.cloudinary.uploader.upload')
    @patch('dashboard.views.is_cloudinary_configured', return_value=True)
    def test_save_embeds_uploaded_photo_and_form_identity_in_cloudinary_document(
        self,
        _mock_cloudinary_configured,
        mock_upload,
        _mock_record_upload,
    ):
        mock_upload.return_value = {
            'public_id': 'student_mentorship_documents/22C11A1218/22C11A1218.docx',
            'secure_url': 'https://res.cloudinary.com/test/raw/upload/22C11A1218.docx',
            'resource_type': 'raw',
        }
        post_data = {
            'ht_no': '22c11a1218',
            'readmitted_student': 'No',
            'lateral_entry_student': 'No',
            'branch': 'CSE(AI&ML)',
            'admission_year': '2022',
            'regulation': 'R22',
            'info_student_name': 'Cloudinary Test Student',
            'father_name': 'Test Father',
            'mother_name': 'Test Mother',
            'address': 'Test Address',
            'permanent_address': 'Test Address',
            'communication_address': 'Test Address',
            'gender': 'Male',
            'blood_group': 'O+',
            'allergies': 'None',
            'student_mobile': '9876543210',
            'parent_mobile': '9876543211',
            'student_email': 'student@anurag.ac.in',
            'parent_email': 'parent@example.com',
            'ssc_school_name': 'Test School',
            'ssc_place': 'Test Place',
            'ssc_board': 'State Board',
            'ssc_percentage': '90',
            'inter_college_name': 'Test College',
            'inter_place': 'Test Place',
            'inter_board': 'State Board',
            'inter_percentage': '90',
            'student_photo': SimpleUploadedFile(
                'student-photo.jpg',
                make_test_image_bytes(),
                content_type='image/jpeg',
            ),
        }
        for semester_number in range(1, 9):
            post_data[f'sgpa_sem{semester_number}'] = '8'
            post_data[f'cgpa_sem{semester_number}'] = '8'
            post_data[f'sem{semester_number}_attendance'] = '85.5'
            post_data[f'sem{semester_number}_academic_year'] = (
                '2022-2023',
                '2023-2024',
                '2024-2025',
                '2025-2026',
                '2026-2027',
                '2027-2028',
                '2028-2029',
                '2029-2030',
            )[semester_number - 1]

        self.sign_in_student('22C11A1218')
        response = self.client.post(reverse('dashboard:mentoring_tab'), post_data)

        self.assertEqual(response.status_code, 302)
        saved_mentoring = StudentMentoring.objects.order_by('-created_at').first()
        self.assertEqual(saved_mentoring.student_id, self.client.session['mentoring_student_id'])
        self.assertEqual(
            [
                saved_mentoring.semester_data[str(number)]['academic_year']
                for number in range(1, 9)
            ],
            [
                '2022-2023',
                '2023-2024',
                '2024-2025',
                '2025-2026',
                '2026-2027',
                '2027-2028',
                '2028-2029',
                '2029-2030',
            ],
        )
        uploaded_document = mock_upload.call_args.args[0]
        document = Document(io.BytesIO(uploaded_document.read()))
        document_text = ''.join(
            element.text or ''
            for element in document._element.xpath('.//w:t')
        )
        table_texts = [
            ' '.join(cell.text.split())
            for table in document.tables
            for row in table.rows
            for cell in row.cells
        ]
        for academic_year, year_label, semester_label in (
            ('2022-2023', 'I B.Tech', 'FIRST SEMESTER'),
            ('2023-2024', 'I B.Tech', 'SECOND SEMESTER'),
            ('2024-2025', 'II B.Tech', 'FIRST SEMESTER'),
            ('2025-2026', 'II B.Tech', 'SECOND SEMESTER'),
            ('2026-2027', 'III B.Tech', 'FIRST SEMESTER'),
            ('2027-2028', 'III B.Tech', 'SECOND SEMESTER'),
            ('2028-2029', 'IV B.Tech', 'FIRST SEMESTER'),
            ('2029-2030', 'IV B.Tech', 'SECOND SEMESTER'),
        ):
            expected_heading = f'ACADEMIC YEAR: {academic_year} {year_label}. {semester_label}'
            self.assertTrue(any(expected_heading in text for text in table_texts))
        self.assertEqual(document_text.count('85.5'), 8)
        self.assertIn('SEMESTER ATTENDANCE', document_text)
        self.assertEqual(
            [
                ''.join(text.text or '' for text in row.cells[index]._tc.xpath('.//w:t'))
                for index in range(1, 9)
                for row in (document.tables[5].rows[2], document.tables[5].rows[3])
            ],
            ['8'] * 16,
        )
        identity_labels = (
            'Hall Ticket No.',
            'Name of the Student',
            'Program',
            'Branch / Specialization',
        )
        identity_table = next(
            table for table in document._element.xpath('.//w:tbl')
            if tuple(
                ''.join(text.text or '' for text in row.xpath('./w:tc[1]//w:t')).strip()
                for row in table.xpath('./w:tr')
            ) == identity_labels
        )
        self.assertEqual(
            [
                ''.join(
                    text.text or ''
                    for text in row.xpath('./w:tc[2]//w:t')
                ).strip()
                for row in identity_table.xpath('./w:tr')
            ],
            ['22C11A1218', 'Cloudinary Test Student', 'B.Tech', 'CSE(AI&ML)'],
        )
        photo_textbox = next(
            textbox for textbox in document._element.xpath('.//w:txbxContent')
            if any(element.tag.endswith('}drawing') for element in textbox.iter())
        )
        self.assertNotIn(
            'Photograph',
            ''.join(
                element.text or ''
                for element in photo_textbox.iter()
                if element.tag.endswith('}t')
            ),
        )
        self.assertEqual(len(document.inline_shapes), 1)
        image_width = document.inline_shapes[0].width
        image_height = document.inline_shapes[0].height
        self.assertAlmostEqual(image_width / image_height, 5 / 6, places=2)
        self.assertEqual(
            mock_upload.call_args.kwargs['public_id'],
            'student_mentorship_documents/22C11A1218/22C11A1218.docx',
        )


class DashboardTests(TestCase):
    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_project_catalog_shows_only_federated_folder(self):
        response = self.client.get(reverse('dashboard:projects'))

        folder_url = reverse('dashboard:federated_engineering_and_federated_learning')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'FEDERATED ENGINEERING AND FEDERATED LEARNING')
        self.assertContains(response, f'href="{folder_url}"')
        self.assertNotContains(response, 'AI Domain')
        self.assertNotContains(response, 'Machine Learning Domain')

    @override_settings(ROOT_URLCONF='engineeringcollege.urls', SECURE_SSL_REDIRECT=False)
    def test_all_project_and_domain_pages_are_removed(self):
        urls = (
            reverse('dashboard:project_domain', args=['ai']),
            reverse('dashboard:project_detail', args=['ai', 'example-project']),
            reverse('dashboard:kavach_demo'),
            reverse('dashboard:project_policy_pdf', args=['privacy-policy']),
            reverse(
                'dashboard:download_engineeringcollege_project',
            ),
            reverse('dashboard:project_download_payment'),
            reverse(
                'dashboard:download_project_zip',
                args=['machine-learning', 'example-project'],
            ),
            reverse(
                'dashboard:project_zip_payment',
                args=['machine-learning', 'example-project'],
            ),
        )

        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 410)

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_login_page(self):
        response = self.client.get(reverse('dashboard:login'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Engineering College')

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_mobile_dashboard_page_is_available_without_admin_login(self):
        response = self.client.get(reverse('dashboard:mobile_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Engineering College')
        self.assertContains(response, 'Department Command Center')

    @override_settings(
        GOOGLE_OAUTH_CLIENT_ID='test-client-id',
        GOOGLE_OAUTH_CLIENT_SECRET='test-client-secret',
        SECURE_SSL_REDIRECT=False,
    )
    @patch('dashboard.views.requests.get')
    @patch('dashboard.views.requests.post')
    def test_mobile_google_callback_survives_lost_browser_session(self, mock_post, mock_get):
        student = Student.objects.create(
            ht_no='22IT001',
            student_name='Mobile Student',
            email='mobile@example.com',
        )
        start_response = self.client.get(
            reverse('dashboard:google_login'),
            {'role': 'student', 'mobile': '1', 'continue': '1'},
        )
        state = parse_qs(urlparse(start_response['Location']).query)['state'][0]

        self.client.cookies.clear()
        mock_post.return_value = Mock(
            status_code=200,
            json=lambda: {'access_token': 'access-token'},
        )
        mock_get.return_value = Mock(
            status_code=200,
            json=lambda: {'email': student.email, 'email_verified': True},
        )

        callback_response = self.client.get(
            reverse('dashboard:google_callback'),
            {'code': 'auth-code', 'state': state},
        )

        self.assertEqual(callback_response.status_code, 302)
        self.assertTrue(callback_response['Location'].startswith('engineeringcollegeprojects://auth?token='))

        token = parse_qs(urlparse(callback_response['Location']).query)['token'][0]
        complete_response = self.client.get(
            reverse('dashboard:google_mobile_complete'),
            {'token': token},
        )

        self.assertEqual(complete_response.status_code, 302)
        self.assertEqual(complete_response['Location'], reverse('dashboard:add_student'))
        self.assertTrue(self.client.session['student_logged_in'])
        self.assertEqual(self.client.session['student_id'], student.id)
        self.assertEqual(self.client.session['student_display_name'], student.student_name)

    @override_settings(
        GOOGLE_OAUTH_CLIENT_ID='test-client-id',
        GOOGLE_OAUTH_CLIENT_SECRET='test-client-secret',
        SECURE_SSL_REDIRECT=False,
    )
    @patch('dashboard.views.requests.get')
    @patch('dashboard.views.requests.post')
    def test_google_student_login_accepts_normalized_non_gmail_email(self, mock_post, mock_get):
        student = Student.objects.create(
            ht_no='22IT002',
            student_name='Workspace Student',
            email='  Workspace.Student@college.edu  ',
        )
        start_response = self.client.get(
            reverse('dashboard:google_login'),
            {'role': 'student'},
        )
        state = parse_qs(urlparse(start_response['Location']).query)['state'][0]

        mock_post.return_value = Mock(
            status_code=200,
            json=lambda: {'access_token': 'access-token'},
        )
        mock_get.return_value = Mock(
            status_code=200,
            json=lambda: {'email': 'workspace.student@COLLEGE.edu', 'email_verified': True},
        )

        callback_response = self.client.get(
            reverse('dashboard:google_callback'),
            {'code': 'auth-code', 'state': state},
        )

        self.assertEqual(callback_response.status_code, 302)
        self.assertEqual(callback_response['Location'], reverse('dashboard:add_student'))
        self.assertTrue(self.client.session['student_logged_in'])
        self.assertEqual(self.client.session['student_id'], student.id)

    @override_settings(
        GOOGLE_OAUTH_CLIENT_ID='test-client-id',
        GOOGLE_OAUTH_CLIENT_SECRET='test-client-secret',
        SECURE_SSL_REDIRECT=False,
    )
    @patch('dashboard.views.requests.get')
    @patch('dashboard.views.requests.post')
    def test_google_student_login_allows_unlinked_gmail(self, mock_post, mock_get):
        start_response = self.client.get(
            reverse('dashboard:google_login'),
            {'role': 'student'},
        )
        state = parse_qs(urlparse(start_response['Location']).query)['state'][0]

        mock_post.return_value = Mock(
            status_code=200,
            json=lambda: {'access_token': 'access-token'},
        )
        mock_get.return_value = Mock(
            status_code=200,
            json=lambda: {
                'email': 'new.student@gmail.com',
                'email_verified': True,
                'name': 'New Student',
            },
        )

        callback_response = self.client.get(
            reverse('dashboard:google_callback'),
            {'code': 'auth-code', 'state': state},
        )

        self.assertEqual(callback_response.status_code, 302)
        self.assertEqual(callback_response['Location'], reverse('dashboard:add_student'))
        self.assertTrue(self.client.session['student_logged_in'])
        self.assertEqual(self.client.session['student_username'], 'new.student@gmail.com')
        self.assertEqual(self.client.session['student_display_name'], 'New Student')
        self.assertNotIn('student_id', self.client.session)

    @override_settings(
        GOOGLE_OAUTH_CLIENT_ID='test-client-id',
        GOOGLE_OAUTH_CLIENT_SECRET='test-client-secret',
        SECURE_SSL_REDIRECT=False,
    )
    @patch('dashboard.views.requests.get')
    @patch('dashboard.views.requests.post')
    def test_google_faculty_login_uses_matching_faculty_name(self, mock_post, mock_get):
        faculty = Faculty.objects.create(
            staff_name='Consistent Faculty Name',
            employee_code='GMAILFAC001',
            email='  Faculty@Example.com  ',
        )
        start_response = self.client.get(
            reverse('dashboard:google_login'),
            {'role': 'admin', 'continue': '1'},
        )
        state = parse_qs(urlparse(start_response['Location']).query)['state'][0]

        mock_post.return_value = Mock(
            status_code=200,
            json=lambda: {'access_token': 'access-token'},
        )
        mock_get.return_value = Mock(
            status_code=200,
            json=lambda: {
                'email': 'faculty@example.com',
                'email_verified': True,
                'name': 'Different Gmail Name',
                'given_name': 'Different',
                'family_name': 'Gmail Name',
            },
        )

        callback_response = self.client.get(
            reverse('dashboard:google_callback'),
            {'code': 'auth-code', 'state': state},
        )

        self.assertEqual(callback_response.status_code, 302)
        self.assertEqual(callback_response['Location'], reverse('dashboard:add_faculty'))
        user = get_user_model().objects.get(email='faculty@example.com')
        self.assertEqual(user.get_full_name(), faculty.staff_name)
        self.assertTrue(user.is_staff)

    @override_settings(
        GOOGLE_OAUTH_CLIENT_ID='test-client-id',
        GOOGLE_OAUTH_CLIENT_SECRET='test-client-secret',
        SECURE_SSL_REDIRECT=False,
    )
    @patch('dashboard.views.requests.get')
    @patch('dashboard.views.requests.post')
    def test_google_faculty_login_allows_unlinked_gmail(self, mock_post, mock_get):
        start_response = self.client.get(
            reverse('dashboard:google_login'),
            {'role': 'admin'},
        )
        state = parse_qs(urlparse(start_response['Location']).query)['state'][0]

        mock_post.return_value = Mock(
            status_code=200,
            json=lambda: {'access_token': 'access-token'},
        )
        mock_get.return_value = Mock(
            status_code=200,
            json=lambda: {
                'email': 'new.faculty@gmail.com',
                'email_verified': True,
                'name': 'New Faculty',
            },
        )

        callback_response = self.client.get(
            reverse('dashboard:google_callback'),
            {'code': 'auth-code', 'state': state},
        )

        self.assertEqual(callback_response.status_code, 302)
        self.assertEqual(callback_response['Location'], reverse('dashboard:add_faculty'))
        user = get_user_model().objects.get(email='new.faculty@gmail.com')
        self.assertEqual(user.get_full_name(), 'New Faculty')
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_active)

    def test_pdf_generation_uses_dedicated_assets_boundary(self):
        self.assertEqual(STUDENT_PDF_TEMPLATE, 'dashboard/student_pdf.html')
        self.assertEqual(FACULTY_PDF_TEMPLATE, 'dashboard/faculty_pdf.html')

    def test_faculty_pdf_header_only_contains_report_title(self):
        template_path = Path(__file__).parent / 'templates' / 'dashboard' / 'faculty_pdf.html'
        template = template_path.read_text(encoding='utf-8')
        header = template.split('<!-- 1. PERSONAL INFORMATION -->', 1)[0]

        self.assertIn('FACULTY PROFILE REPORT', header)
        self.assertNotIn('ENGINEERING COLLEGE', header)
        self.assertNotIn('DEPARTMENT OF INFORMATION TECHNOLOGY', header)
        self.assertNotIn('Employee Code:', header)
        self.assertNotIn('Generated:', header)
        self.assertIn('photo-box', header.split('<body>', 1)[1])

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_only_federated_domain_folder_is_available(self):
        domain_root = Path(dashboard_views.PROJECT_DOMAIN_ROOT)

        for domain_slug in dashboard_views.PROJECT_DOMAINS:
            with self.subTest(domain=domain_slug):
                self.assertTrue((domain_root / domain_slug / 'projects.json').is_file())

                canonical = reverse('dashboard:project_domain', args=[domain_slug])
                response = self.client.get(canonical)
                if domain_slug == 'federated-engineering-and-federated-learning':
                    self.assertEqual(response.status_code, 200)
                    self.assertContains(
                        response,
                        'FEDERATED ENGINEERING AND FEDERATED LEARNING',
                    )
                    self.assertContains(
                        response,
                        'Scalable, interpretable, and privacy-preserving feature engineering',
                    )
                else:
                    self.assertEqual(response.status_code, 410)

                root_response = self.client.get(f'/{domain_slug}/')
                self.assertEqual(root_response.status_code, 404)

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_federated_project_detail_shows_citation_and_publisher_link(self):
        project_slug = 'scalable-interpretable-privacy-preserving-feature-engineering'
        response = self.client.get(
            reverse(
                'dashboard:project_detail',
                args=['federated-engineering-and-federated-learning', project_slug],
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '74 studies from 2020–2025')
        self.assertContains(response, 'Evolving Systems 17, 92 (2026)')
        self.assertContains(
            response,
            'href="https://doi.org/10.1007/s12530-026-09852-8"',
        )
        self.assertContains(response, 'View Publisher Version')
        self.assertContains(response, 'Download Executable Project ZIP')
        content = response.content.decode()
        self.assertLess(content.index('data-project-tab="execute"'),
                        content.index('data-project-tab="source-code"'))
        self.assertContains(response, 'id="experiment-settings"')
        self.assertContains(response, 'id="metric-grid"')
        self.assertContains(response, 'Run Experiment')
        self.assertContains(response, 'Synthetic records')
        self.assertContains(response, 'Selected Features')
        self.assertContains(response, 'What the review covers')
        self.assertContains(response, 'Upload my labeled CSV dataset')
        self.assertContains(response, 'Enter one record and predict')
        self.assertNotContains(response, '.pdf')
        self.assertNotContains(response, 'Live Demo')
        self.assertNotContains(response, '/car-price/')

    @override_settings(SECURE_SSL_REDIRECT=False, RATELIMIT_ENABLE=False)
    def test_federated_execute_tab_runs_project_and_returns_report(self):
        report = {
            'experiment': 'synthetic-horizontal-federated-feature-engineering',
            'metrics': {'accuracy': 0.75},
        }
        completed = Mock(returncode=0, stdout=json.dumps(report), stderr='')
        settings_payload = {
            'samples': 600,
            'clients': 3,
            'selected_features': 5,
            'epsilon': 2.5,
            'seed': 42,
        }
        with patch.object(
            dashboard_views.subprocess,
            'run',
            return_value=completed,
        ) as run:
            response = self.client.post(
                reverse('dashboard:federated_project_execute'),
                data=json.dumps(settings_payload),
                content_type='application/json',
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), report)
        command = run.call_args.args[0]
        self.assertEqual(
            command[1:],
            [
                '-m', 'federated_feature_engineering.cli',
                '--samples', '600',
                '--clients', '3',
                '--selected-features', '5',
                '--epsilon', '2.5',
                '--seed', '42',
            ],
        )
        self.assertTrue(
            (Path(run.call_args.kwargs['cwd']) /
             'federated_feature_engineering' / 'cli.py').is_file()
        )
        self.assertEqual(run.call_args.kwargs['timeout'], 30)
        self.assertEqual(run.call_args.kwargs['capture_output'], True)

    @override_settings(SECURE_SSL_REDIRECT=False, RATELIMIT_ENABLE=False)
    def test_federated_execute_runs_cli_with_browser_csrf(self):
        client = Client(enforce_csrf_checks=True)
        page = client.get(
            reverse(
                'dashboard:project_detail',
                args=[
                    'federated-engineering-and-federated-learning',
                    'scalable-interpretable-privacy-preserving-feature-engineering',
                ],
            )
        )
        self.assertEqual(page.status_code, 200)

        csrf_token = client.cookies['csrftoken'].value
        response = client.post(
            reverse('dashboard:federated_project_execute'),
            data=json.dumps({'samples': 400, 'clients': 4}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertEqual(response.status_code, 200)
        report = response.json()
        self.assertEqual(
            report['experiment'],
            'synthetic-horizontal-federated-feature-engineering',
        )
        self.assertIn('accuracy', report['metrics'])
        self.assertEqual(report['data']['kind'], 'synthetic')

    @override_settings(SECURE_SSL_REDIRECT=False, RATELIMIT_ENABLE=False)
    def test_federated_execute_processes_uploaded_labeled_csv(self):
        project_root = (
            Path(dashboard_views.PROJECT_DOMAIN_ROOT)
            / 'federated-engineering-and-federated-learning'
            / 'scalable-interpretable-privacy-preserving-feature-engineering'
        )
        csv_bytes = (
            project_root / 'Test Cases' / 'sample_training.csv'
        ).read_bytes()
        completed = Mock(
            returncode=0,
            stdout=json.dumps({'experiment': 'horizontal-federated-feature-engineering'}),
            stderr='',
        )
        form_data = {
            'mode': 'uploaded_csv',
            'samples': '1200',
            'clients': '3',
            'selected_features': '5',
            'epsilon': '2.5',
            'seed': '42',
            'dataset': SimpleUploadedFile(
                'training.csv',
                csv_bytes,
                content_type='text/csv',
            ),
        }
        with patch.object(
            dashboard_views.subprocess,
            'run',
            return_value=completed,
        ) as run:
            response = self.client.post(
                reverse('dashboard:federated_project_execute'),
                data=form_data,
            )

        self.assertEqual(response.status_code, 200)
        request_payload = json.loads(run.call_args.kwargs['input'])
        self.assertEqual(request_payload['mode'], 'uploaded_csv')
        self.assertEqual(len(request_payload['features']), 200)
        self.assertEqual(len(request_payload['labels']), 200)
        self.assertEqual(len(request_payload['groups']), 200)
        self.assertEqual(request_payload['settings']['samples'], 200)
        self.assertEqual(request_payload['settings']['clients'], 3)

    @override_settings(SECURE_SSL_REDIRECT=False, RATELIMIT_ENABLE=False)
    def test_federated_uploaded_csv_runs_end_to_end(self):
        project_root = (
            Path(dashboard_views.PROJECT_DOMAIN_ROOT)
            / 'federated-engineering-and-federated-learning'
            / 'scalable-interpretable-privacy-preserving-feature-engineering'
        )
        csv_bytes = (project_root / 'Test Cases' / 'sample_training.csv').read_bytes()

        response = self.client.post(
            reverse('dashboard:federated_project_execute'),
            data={
                'mode': 'uploaded_csv',
                'clients': '3',
                'selected_features': '5',
                'epsilon': '2.5',
                'seed': '42',
                'dataset': SimpleUploadedFile(
                    'training.csv',
                    csv_bytes,
                    content_type='text/csv',
                ),
            },
        )

        self.assertEqual(response.status_code, 200, response.content.decode())
        report = response.json()
        self.assertEqual(report['data']['kind'], 'uploaded_csv')
        self.assertEqual(report['data']['total_samples'], 200)
        self.assertIn('accuracy', report['metrics'])
        self.assertEqual(report['federation']['clients'], 3)

    @override_settings(SECURE_SSL_REDIRECT=False, RATELIMIT_ENABLE=False)
    def test_federated_execute_processes_single_record_inputs(self):
        completed = Mock(
            returncode=0,
            stdout=json.dumps({'prediction': {'label': 1}}),
            stderr='',
        )
        form_data = {
            'mode': 'record',
            'samples': '400',
            'clients': '4',
            'selected_features': '5',
            'epsilon': '1',
            'seed': '17',
            **{f'x{index}': str(index / 2) for index in range(6)},
        }
        with patch.object(
            dashboard_views.subprocess,
            'run',
            return_value=completed,
        ) as run:
            response = self.client.post(
                reverse('dashboard:federated_project_execute'),
                data=form_data,
            )

        self.assertEqual(response.status_code, 200)
        request_payload = json.loads(run.call_args.kwargs['input'])
        self.assertEqual(request_payload['mode'], 'record')
        self.assertEqual(request_payload['features'], [index / 2 for index in range(6)])

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_federated_sample_csv_download_is_synthetic_and_valid(self):
        response = self.client.get(reverse('dashboard:federated_project_sample_csv'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv; charset=utf-8')
        self.assertIn('attachment;', response['Content-Disposition'])
        content = b''.join(response.streaming_content).decode('utf-8')
        self.assertTrue(
            content.startswith('x0,x1,x2,x3,x4,x5,label,protected_group\r\n')
        )
        self.assertEqual(len(content.splitlines()), 201)

    @override_settings(SECURE_SSL_REDIRECT=False, RATELIMIT_ENABLE=False)
    def test_federated_execute_handles_failed_project_run(self):
        completed = Mock(returncode=1, stdout='', stderr='demo failed')
        with patch.object(
            dashboard_views.subprocess,
            'run',
            return_value=completed,
        ):
            response = self.client.post(
                reverse('dashboard:federated_project_execute'),
                data='{}',
                content_type='application/json',
            )

        self.assertEqual(response.status_code, 500)
        self.assertIn('error', response.json())

    @override_settings(SECURE_SSL_REDIRECT=False, RATELIMIT_ENABLE=False)
    def test_federated_execute_rejects_get_requests(self):
        response = self.client.get(reverse('dashboard:federated_project_execute'))

        self.assertEqual(response.status_code, 405)

    @override_settings(SECURE_SSL_REDIRECT=False, RATELIMIT_ENABLE=False)
    def test_federated_execute_rejects_invalid_gui_settings(self):
        invalid_payloads = (
            (b'{bad json', 'application/json', 'valid JSON'),
            (json.dumps({'samples': 10000}), 'application/json', 'between 200 and 5,000'),
            (json.dumps({'clients': 20}), 'application/json', 'between 2 and 16'),
            (json.dumps({'unexpected': 1}), 'application/json', 'unsupported'),
        )
        for payload, content_type, expected_message in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.client.post(
                    reverse('dashboard:federated_project_execute'),
                    data=payload,
                    content_type=content_type,
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn(expected_message, response.json()['error'])

    @override_settings(SECURE_SSL_REDIRECT=False, RATELIMIT_ENABLE=False)
    def test_federated_execute_returns_timeout_error(self):
        with patch.object(
            dashboard_views.subprocess,
            'run',
            side_effect=dashboard_views.subprocess.TimeoutExpired('python', 30),
        ):
            response = self.client.post(
                reverse('dashboard:federated_project_execute'),
                data='{}',
                content_type='application/json',
            )

        self.assertEqual(response.status_code, 504)
        self.assertIn('error', response.json())

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_federated_project_source_download_contains_executable_code_and_docs(self):
        response = self.client.get(
            reverse('dashboard:federated_project_source_code')
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/zip')
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            names = archive.namelist()

        self.assertTrue(
            any(name.endswith('/Source Code/README.md') for name in names)
        )
        self.assertTrue(
            any(name.endswith('/Source Code/federated_feature_engineering/experiment.py')
                for name in names)
        )
        self.assertTrue(
            any(name.endswith('/Documentation/PROJECT_DESIGN.md') for name in names)
        )
        self.assertTrue(
            any(name.endswith('/Test Cases/sample_training.csv') for name in names)
        )
        self.assertFalse(any(name.lower().endswith('.pdf') for name in names))

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_registered_project_detail_page_is_removed_but_source_remains(self):
        project_folder = (
            Path(dashboard_views.PROJECT_DOMAIN_ROOT)
            / 'software-engineering'
            / 'engineeringcollege-project'
        )
        self.assertTrue(project_folder.is_dir())

        response = self.client.get(
            reverse(
                'dashboard:project_detail',
                args=['software-engineering', 'engineeringcollege-project'],
            )
        )

        self.assertEqual(response.status_code, 410)
        root_response = self.client.get('/software-engineering/engineeringcollege-project/')
        self.assertEqual(root_response.status_code, 404)

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_project_detail_page_is_removed(self):
        response = self.client.get(
            reverse(
                'dashboard:project_detail',
                args=['security', 'kavach-secure-file-sharing'],
            )
        )

        self.assertEqual(response.status_code, 410)

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_demo_exposes_clean_local_standalone_url(self):
        session = self.client.session
        session['google_oauth_email'] = 'sender.student@gmail.com'
        session['google_oauth_name'] = 'Sender Student'
        session['kavach_gmail_verified'] = True
        session.save()

        response = self.client.get(reverse('dashboard:kavach_demo'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Open KAVACH Exchange')
        self.assertContains(response, 'Current KAVACH page')
        self.assertContains(response, 'Hosted Render page')
        self.assertNotContains(response, 'Open Local KAVACH')
        self.assertNotContains(response, 'href="http://127.0.0.1:8010/accounts/register/"')
        self.assertNotContains(response, "window.open('http://127.0.0.1:8010/accounts/register/'")
        self.assertNotContains(response, 'http://[127.0.0.1]')

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_demo_only_shows_registration_until_gmail_verified(self):
        response = self.client.get(reverse('dashboard:kavach_demo'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'KAVACH Registration')
        self.assertContains(response, 'Visual Flow: Step 1 to Step 15')
        self.assertContains(response, 'Sent message: Hello Student')
        self.assertContains(response, 'Received message: Hello Student')
        self.assertNotContains(response, 'Open Local KAVACH')
        self.assertNotContains(response, 'Sender Upload')
        self.assertNotContains(response, 'Receiver Download')
        self.assertNotContains(response, 'Recent Encrypted Transfers')

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_sender_must_sign_in_with_gmail(self):
        Student.objects.create(
            ht_no='22ITKAV001',
            student_name='Receiver Student',
            email='receiver.student@gmail.com',
        )

        response = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'sender_upload',
                'receiver_email': 'receiver.student@gmail.com',
                'secure_file': SimpleUploadedFile('secret.txt', b'secret data', content_type='text/plain'),
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Please sign in with a verified Gmail account')
        self.assertEqual(KavachSecureFile.objects.count(), 0)

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_signed_sender_selects_receiver_gmail(self):
        Student.objects.create(
            ht_no='22ITKAV002',
            student_name='Hidden Existing Student',
            email='ramadevinaidu16@gmail.com',
        )
        session = self.client.session
        session['google_oauth_email'] = 'sender.student@gmail.com'
        session['google_oauth_name'] = 'Sender Student'
        session['kavach_gmail_verified'] = True
        session.save()

        page_response = self.client.get(reverse('dashboard:kavach_demo'))
        self.assertContains(page_response, 'Sender Student &lt;sender.student@gmail.com&gt;')
        self.assertContains(page_response, 'placeholder="receiver@gmail.com"')
        self.assertNotContains(page_response, 'ramadevinaidu16@gmail.com')

        response = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'sender_upload',
                'receiver_email': 'receiver.student@gmail.com',
                'secure_file': SimpleUploadedFile('secret.txt', b'secret data', content_type='text/plain'),
            },
        )

        self.assertEqual(response.status_code, 200)
        secure_file = KavachSecureFile.objects.get()
        self.assertEqual(secure_file.sender_email, 'sender.student@gmail.com')
        self.assertEqual(secure_file.receiver_email, 'receiver.student@gmail.com')
        self.assertEqual(secure_file.file_sha256_hash, hashlib.sha256(b'secret data').hexdigest())
        self.assertEqual(secure_file.signature_algorithm, 'Ed25519-SHA256')
        self.assertEqual(secure_file.aes_key, '')
        self.assertTrue(secure_file.encrypted_aes_key)
        self.assertTrue(secure_file.receiver_public_key)
        self.assertIsNotNone(secure_file.expires_at)
        self.assertTrue(secure_file.digital_signature)
        self.assertTrue(secure_file.uploader_public_key)
        self.assertContains(response, hashlib.sha256(b'secret data').hexdigest())
        self.assertContains(response, 'Ed25519-SHA256')
        self.assertContains(response, 'Shared With Me')
        self.assertContains(response, 'shared with receiver.student@gmail.com')
        self.assertTrue(AuditLog.objects.filter(
            user='sender.student@gmail.com',
            action='file_uploaded',
            file='secret.txt',
            status=AuditLog.STATUS_SUCCESS,
        ).exists())
        self.assertTrue(AuditLog.objects.filter(action='file_encrypted', file='secret.txt').exists())
        self.assertTrue(AuditLog.objects.filter(action='file_shared', file='secret.txt').exists())

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_accepts_common_and_unknown_file_formats(self):
        session = self.client.session
        session['google_oauth_email'] = 'sender.student@gmail.com'
        session['google_oauth_name'] = 'Sender Student'
        session['kavach_gmail_verified'] = True
        session.save()

        samples = [
            ('photo.jpg', b'\xff\xd8image-bytes', 'image/jpeg', 'Image'),
            ('notes.docx', b'docx-bytes', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'Document'),
            ('sheet.xlsx', b'xlsx-bytes', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'Spreadsheet'),
            ('slides.pptx', b'pptx-bytes', 'application/vnd.openxmlformats-officedocument.presentationml.presentation', 'Presentation'),
            ('paper.pdf', b'%PDF-1.4', 'application/pdf', 'PDF'),
            ('sound.mp3', b'audio-bytes', 'audio/mpeg', 'Audio'),
            ('movie.mp4', b'video-bytes', 'video/mp4', 'Video'),
            ('custom.anything', b'custom-bytes', 'application/octet-stream', 'Other'),
        ]
        uploaded_access_codes = {}

        for filename, payload, content_type, expected_category in samples:
            response = self.client.post(
                reverse('dashboard:kavach_demo'),
                {
                    'action': 'sender_upload',
                    'receiver_email': 'receiver.student@gmail.com',
                    'secure_file': SimpleUploadedFile(filename, payload, content_type=content_type),
                },
            )
            self.assertEqual(response.status_code, 200)
            uploaded_access_codes[filename] = response.context['uploaded_transfer']['access_code']
            secure_file = KavachSecureFile.objects.get(original_filename=filename)
            self.assertEqual(secure_file.file_category, expected_category)
            self.assertEqual(secure_file.content_type, content_type)

        secure_file = KavachSecureFile.objects.get(original_filename='sheet.xlsx')
        session = self.client.session
        session['google_oauth_email'] = 'receiver.student@gmail.com'
        session['google_oauth_name'] = 'Receiver Student'
        session['kavach_gmail_verified'] = True
        session.save()
        download_response = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'receiver_download',
                'transfer_id': secure_file.transfer_id,
                'access_code': uploaded_access_codes['sheet.xlsx'],
            },
        )

        self.assertEqual(download_response.status_code, 200)
        self.assertEqual(download_response.content, b'xlsx-bytes')
        self.assertEqual(
            download_response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_page_only_shows_logged_in_user_transfers(self):
        KavachSecureFile.objects.create(
            transfer_id='VISIBLE123',
            sender_email='sender.student@gmail.com',
            receiver_email='receiver.student@gmail.com',
            original_filename='mine.txt',
            encrypted_file='kavach/encrypted/mine.aesgcm',
            file_size=10,
            content_type='text/plain',
            aes_key='a' * 44,
            aes_nonce='b' * 16,
            access_code_hash='c' * 64,
        )
        KavachSecureFile.objects.create(
            transfer_id='HIDDEN123',
            sender_email='ramadevinaidu16@gmail.com',
            receiver_email='vijay.kambhampati@gmail.com',
            original_filename='theirs.txt',
            encrypted_file='kavach/encrypted/theirs.aesgcm',
            file_size=10,
            content_type='text/plain',
            aes_key='a' * 44,
            aes_nonce='b' * 16,
            access_code_hash='d' * 64,
        )
        session = self.client.session
        session['google_oauth_email'] = 'receiver.student@gmail.com'
        session['google_oauth_name'] = 'Receiver Student'
        session['kavach_gmail_verified'] = True
        session.save()

        response = self.client.get(reverse('dashboard:kavach_demo'))

        self.assertContains(response, 'VISIBLE123')
        self.assertContains(response, 'mine.txt')
        self.assertNotContains(response, 'HIDDEN123')
        self.assertNotContains(response, 'theirs.txt')
        self.assertNotContains(response, 'ramadevinaidu16@gmail.com')
        self.assertNotContains(response, 'vijay.kambhampati@gmail.com')

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_user_dashboard_shows_file_and_activity_sections(self):
        KavachSecureFile.objects.create(
            transfer_id='SENT123',
            sender_email='sender.student@gmail.com',
            receiver_email='receiver.student@gmail.com',
            original_filename='sent.txt',
            encrypted_file='kavach/encrypted/sent.aesgcm',
            file_size=10,
            content_type='text/plain',
            aes_nonce='b' * 16,
            access_code_hash='c' * 64,
        )
        KavachSecureFile.objects.create(
            transfer_id='RECV123',
            sender_email='other.student@gmail.com',
            receiver_email='sender.student@gmail.com',
            original_filename='received.txt',
            encrypted_file='kavach/encrypted/received.aesgcm',
            file_size=10,
            content_type='text/plain',
            aes_nonce='b' * 16,
            access_code_hash='d' * 64,
        )
        AuditLog.objects.create(
            user='sender.student@gmail.com',
            action='file_shared',
            file='sent.txt',
            ip_address='127.0.0.1',
            status=AuditLog.STATUS_SUCCESS,
        )
        session = self.client.session
        session['google_oauth_email'] = 'sender.student@gmail.com'
        session['google_oauth_name'] = 'Sender Student'
        session['kavach_gmail_verified'] = True
        session.save()

        response = self.client.get(reverse('dashboard:kavach_user_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'My Files')
        self.assertContains(response, 'Shared With Me')
        self.assertContains(response, 'Files I Shared')
        self.assertContains(response, 'Recent Activity')
        self.assertContains(response, 'sent.txt')
        self.assertContains(response, 'received.txt')
        self.assertContains(response, 'file_shared')

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_admin_dashboard_shows_metrics_alerts_and_audit_logs(self):
        UserModel = get_user_model()
        admin_user = UserModel.objects.create_user(
            username='adminuser',
            email='admin@example.com',
            password='password',
            is_staff=True,
        )
        KavachSecureFile.objects.create(
            transfer_id='ADMIN123',
            sender_email='sender.student@gmail.com',
            receiver_email='receiver.student@gmail.com',
            original_filename='admin-file.txt',
            encrypted_file='kavach/encrypted/admin.aesgcm',
            file_size=10,
            content_type='text/plain',
            aes_nonce='b' * 16,
            access_code_hash='c' * 64,
        )
        AuditLog.objects.create(
            user='receiver.student@gmail.com',
            action='wrong_decryption_attempt',
            file='admin-file.txt',
            ip_address='127.0.0.1',
            status=AuditLog.STATUS_FAILED,
        )
        SuspiciousActivity.objects.create(
            user='receiver.student@gmail.com',
            activity_type='repeated_decryption_failures',
            file='admin-file.txt',
            ip_address='127.0.0.1',
            description='3 failed attempts',
            event_count=3,
        )
        self.client.force_login(admin_user)

        response = self.client.get(reverse('dashboard:kavach_admin_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Total Users')
        self.assertContains(response, 'Total Files')
        self.assertContains(response, 'Total Shared Files')
        self.assertContains(response, 'Failed Attempts')
        self.assertContains(response, 'Suspicious Activities')
        self.assertContains(response, 'Audit Logs')
        self.assertContains(response, 'repeated_decryption_failures')
        self.assertContains(response, 'wrong_decryption_attempt')

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_download_requires_selected_receiver_gmail(self):
        Student.objects.create(
            ht_no='22ITKAV003',
            student_name='Receiver Student',
            email='receiver.student@gmail.com',
        )
        session = self.client.session
        session['google_oauth_email'] = 'sender.student@gmail.com'
        session['google_oauth_name'] = 'Sender Student'
        session['kavach_gmail_verified'] = True
        session.save()
        upload_response = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'sender_upload',
                'receiver_email': 'receiver.student@gmail.com',
                'secure_file': SimpleUploadedFile('secret.txt', b'secret data', content_type='text/plain'),
            },
        )
        uploaded_transfer = upload_response.context['uploaded_transfer']
        secure_file = KavachSecureFile.objects.get()

        session = self.client.session
        session['google_oauth_email'] = 'other.student@gmail.com'
        session['google_oauth_name'] = 'Other Student'
        session['kavach_gmail_verified'] = True
        session.save()
        denied_response = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'receiver_download',
                'transfer_id': secure_file.transfer_id,
                'access_code': uploaded_transfer['access_code'],
            },
            follow=True,
        )
        self.assertContains(denied_response, 'different receiver Gmail account')
        self.assertTrue(AuditLog.objects.filter(
            user='other.student@gmail.com',
            action='wrong_decryption_attempt',
            file='secret.txt',
            status=AuditLog.STATUS_FAILED,
        ).exists())

        session = self.client.session
        session['google_oauth_email'] = 'receiver.student@gmail.com'
        session['google_oauth_name'] = 'Receiver Student'
        session['kavach_gmail_verified'] = True
        session.save()
        download_response = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'receiver_download',
                'transfer_id': secure_file.transfer_id,
                'access_code': uploaded_transfer['access_code'],
            },
        )

        self.assertEqual(download_response.status_code, 200)
        self.assertEqual(download_response.content, b'secret data')
        secure_file.refresh_from_db()
        self.assertEqual(secure_file.download_count, 1)
        self.assertTrue(AuditLog.objects.filter(
            user='receiver.student@gmail.com',
            action='file_downloaded',
            file='secret.txt',
            status=AuditLog.STATUS_SUCCESS,
        ).exists())

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_download_blocks_expired_or_revoked_transfer(self):
        session = self.client.session
        session['google_oauth_email'] = 'sender.student@gmail.com'
        session['google_oauth_name'] = 'Sender Student'
        session['kavach_gmail_verified'] = True
        session.save()
        upload_response = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'sender_upload',
                'receiver_email': 'receiver.student@gmail.com',
                'secure_file': SimpleUploadedFile('secret.txt', b'secret data', content_type='text/plain'),
            },
        )
        uploaded_transfer = upload_response.context['uploaded_transfer']
        secure_file = KavachSecureFile.objects.get()

        session = self.client.session
        session['google_oauth_email'] = 'receiver.student@gmail.com'
        session['google_oauth_name'] = 'Receiver Student'
        session['kavach_gmail_verified'] = True
        session.save()

        secure_file.expires_at = timezone.now() - timedelta(minutes=1)
        secure_file.save(update_fields=['expires_at'])
        expired_response = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'receiver_download',
                'transfer_id': secure_file.transfer_id,
                'access_code': uploaded_transfer['access_code'],
            },
            follow=True,
        )
        self.assertContains(expired_response, 'This transfer has expired')
        secure_file.refresh_from_db()
        self.assertEqual(secure_file.download_count, 0)

        secure_file.expires_at = timezone.now() + timedelta(days=1)
        secure_file.is_revoked = True
        secure_file.save(update_fields=['expires_at', 'is_revoked'])
        revoked_response = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'receiver_download',
                'transfer_id': secure_file.transfer_id,
                'access_code': uploaded_transfer['access_code'],
            },
            follow=True,
        )
        self.assertContains(revoked_response, 'This transfer has been revoked')
        secure_file.refresh_from_db()
        self.assertEqual(secure_file.download_count, 0)

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_marks_user_suspicious_after_three_failed_decryption_attempts(self):
        session = self.client.session
        session['google_oauth_email'] = 'sender.student@gmail.com'
        session['google_oauth_name'] = 'Sender Student'
        session['kavach_gmail_verified'] = True
        session.save()
        self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'sender_upload',
                'receiver_email': 'receiver.student@gmail.com',
                'secure_file': SimpleUploadedFile('secret.txt', b'secret data', content_type='text/plain'),
            },
        )
        secure_file = KavachSecureFile.objects.get()

        session = self.client.session
        session['google_oauth_email'] = 'receiver.student@gmail.com'
        session['google_oauth_name'] = 'Receiver Student'
        session['kavach_gmail_verified'] = True
        session.save()
        for index in range(3):
            response = self.client.post(
                reverse('dashboard:kavach_demo'),
                {
                    'action': 'receiver_download',
                    'transfer_id': secure_file.transfer_id,
                    'access_code': f'wrong-code-{index}',
                },
                follow=True,
            )
            self.assertContains(response, 'Invalid transfer ID or access code.')

        alert = SuspiciousActivity.objects.get(
            user='receiver.student@gmail.com',
            activity_type='repeated_decryption_failures',
            file='secret.txt',
        )
        self.assertEqual(alert.status, SuspiciousActivity.STATUS_OPEN)
        self.assertEqual(alert.event_count, 3)

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_alerts_admin_after_download_burst(self):
        request = self.client.get(reverse('dashboard:kavach_demo')).wsgi_request
        request.session['google_oauth_email'] = 'receiver.student@gmail.com'
        for index in range(dashboard_views.DOWNLOAD_BURST_ALERT_LIMIT):
            dashboard_views.audit_log(
                request,
                'file_downloaded',
                file=f'secret-{index}.txt',
                user='receiver.student@gmail.com',
            )

        alert = SuspiciousActivity.objects.get(
            user='receiver.student@gmail.com',
            activity_type='excessive_downloads',
            file=f'secret-{dashboard_views.DOWNLOAD_BURST_ALERT_LIMIT - 1}.txt',
        )
        self.assertEqual(alert.status, SuspiciousActivity.STATUS_OPEN)
        self.assertEqual(alert.event_count, dashboard_views.DOWNLOAD_BURST_ALERT_LIMIT)

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_owner_can_revoke_receiver_access(self):
        session = self.client.session
        session['google_oauth_email'] = 'sender.student@gmail.com'
        session['google_oauth_name'] = 'Sender Student'
        session['kavach_gmail_verified'] = True
        session.save()
        upload_response = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'sender_upload',
                'receiver_email': 'receiver.student@gmail.com',
                'secure_file': SimpleUploadedFile('secret.txt', b'secret data', content_type='text/plain'),
            },
        )
        uploaded_transfer = upload_response.context['uploaded_transfer']
        secure_file = KavachSecureFile.objects.get()

        session = self.client.session
        session['google_oauth_email'] = 'other.student@gmail.com'
        session['google_oauth_name'] = 'Other Student'
        session['kavach_gmail_verified'] = True
        session.save()
        denied_revoke = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'revoke_transfer',
                'transfer_id': secure_file.transfer_id,
            },
            follow=True,
        )
        self.assertContains(denied_revoke, 'Only the owner can revoke')
        secure_file.refresh_from_db()
        self.assertFalse(secure_file.is_revoked)
        self.assertTrue(AuditLog.objects.filter(
            user='other.student@gmail.com',
            action='access_revoked',
            file='secret.txt',
            status=AuditLog.STATUS_FAILED,
        ).exists())

        session = self.client.session
        session['google_oauth_email'] = 'sender.student@gmail.com'
        session['google_oauth_name'] = 'Sender Student'
        session['kavach_gmail_verified'] = True
        session.save()
        revoke_response = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'revoke_transfer',
                'transfer_id': secure_file.transfer_id,
            },
            follow=True,
        )
        self.assertContains(revoke_response, 'Receiver access revoked')
        secure_file.refresh_from_db()
        self.assertTrue(secure_file.is_revoked)
        self.assertTrue(AuditLog.objects.filter(
            user='sender.student@gmail.com',
            action='access_revoked',
            file='secret.txt',
            status=AuditLog.STATUS_SUCCESS,
        ).exists())

        session = self.client.session
        session['google_oauth_email'] = 'receiver.student@gmail.com'
        session['google_oauth_name'] = 'Receiver Student'
        session['kavach_gmail_verified'] = True
        session.save()
        download_response = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'receiver_download',
                'transfer_id': secure_file.transfer_id,
                'access_code': uploaded_transfer['access_code'],
            },
            follow=True,
        )
        self.assertContains(download_response, 'This transfer has been revoked')
        secure_file.refresh_from_db()
        self.assertEqual(secure_file.download_count, 0)
        self.assertTrue(AuditLog.objects.filter(
            user='receiver.student@gmail.com',
            action='revoked_access_attempt',
            file='secret.txt',
            status=AuditLog.STATUS_FAILED,
        ).exists())
        self.assertTrue(SuspiciousActivity.objects.filter(
            user='receiver.student@gmail.com',
            activity_type='revoked_access_attempt',
            file='secret.txt',
            status=SuspiciousActivity.STATUS_OPEN,
        ).exists())

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_kavach_download_blocks_invalid_digital_signature(self):
        Student.objects.create(
            ht_no='22ITKAV004',
            student_name='Receiver Student',
            email='receiver.student@gmail.com',
        )
        session = self.client.session
        session['google_oauth_email'] = 'sender.student@gmail.com'
        session['google_oauth_name'] = 'Sender Student'
        session['kavach_gmail_verified'] = True
        session.save()
        upload_response = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'sender_upload',
                'receiver_email': 'receiver.student@gmail.com',
                'secure_file': SimpleUploadedFile('secret.txt', b'secret data', content_type='text/plain'),
            },
        )
        uploaded_transfer = upload_response.context['uploaded_transfer']
        secure_file = KavachSecureFile.objects.get()
        secure_file.digital_signature = 'tampered-signature'
        secure_file.save(update_fields=['digital_signature'])

        session = self.client.session
        session['google_oauth_email'] = 'receiver.student@gmail.com'
        session['google_oauth_name'] = 'Receiver Student'
        session['kavach_gmail_verified'] = True
        session.save()
        response = self.client.post(
            reverse('dashboard:kavach_demo'),
            {
                'action': 'receiver_download',
                'transfer_id': secure_file.transfer_id,
                'access_code': uploaded_transfer['access_code'],
            },
            follow=True,
        )

        self.assertContains(response, 'Digital signature verification failed')
        secure_file.refresh_from_db()
        self.assertEqual(secure_file.download_count, 0)
        self.assertTrue(AuditLog.objects.filter(
            user='receiver.student@gmail.com',
            action='integrity_check_failed',
            file='secret.txt',
            status=AuditLog.STATUS_FAILED,
        ).exists())
        self.assertTrue(SuspiciousActivity.objects.filter(
            user='receiver.student@gmail.com',
            activity_type='integrity_check_failed',
            file='secret.txt',
            status=SuspiciousActivity.STATUS_OPEN,
        ).exists())

    def test_project_url_normalizer_accepts_markdown_links(self):
        self.assertEqual(
            dashboard_views._normalize_project_url(
                '[127.0.0.1](http://127.0.0.1:8010/accounts/register/)'
            ),
            'http://127.0.0.1:8010/accounts/register/',
        )

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_students_data_route_renders_directory_actions(self):
        user = get_user_model().objects.create_user(
            username='student-list-admin',
            password='testpass123',
            is_staff=True,
        )
        self.client.force_login(user)
        Student.objects.create(
            ht_no='22ITVIEW001',
            student_name='Directory Student',
            year=2,
            sem=1,
        )

        response = self.client.get(reverse('dashboard:students_data'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Hall Ticket Number')
        self.assertContains(response, 'Directory Student')
        self.assertContains(response, reverse('dashboard:student_detail', args=[Student.objects.get(ht_no='22ITVIEW001').id]))
        self.assertContains(response, reverse('dashboard:edit_student', args=[Student.objects.get(ht_no='22ITVIEW001').id]))
        self.assertContains(response, reverse('dashboard:generate_student_pdf', args=[Student.objects.get(ht_no='22ITVIEW001').id]))
        self.assertContains(response, reverse('dashboard:delete_student', args=[Student.objects.get(ht_no='22ITVIEW001').id]))

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_add_student_redirects_to_students_directory(self):
        response = self.client.post(reverse('dashboard:add_student'), {
            'ht_no': '22ITSUBMIT001',
            'student_name': 'Submitted Student',
            'father_name': 'Parent One',
            'mother_name': 'Parent Two',
            'gender': 'Other',
            'nationality': 'Indian',
            'email': 'submitted@example.com',
            'year': '3',
            'sem': '2',
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('dashboard:students_data'))

        list_response = self.client.get(response['Location'])
        self.assertEqual(list_response.status_code, 200)
        self.assertContains(list_response, 'Submitted Student')
        self.assertContains(list_response, '22ITSUBMIT001')

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_add_student_has_complete_caste_category_dropdown(self):
        response = self.client.get(reverse('dashboard:add_student'))

        self.assertEqual(response.status_code, 200)
        for value in (
            'General', 'OC', 'EWS', 'OBC', 'BC-A', 'BC-B', 'BC-C',
            'BC-D', 'BC-E', 'SC', 'ST', 'Others',
        ):
            self.assertContains(response, f'<option value="{value}"', html=False)

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_add_student_hides_main_navigation_links(self):
        response = self.client.get(reverse('dashboard:add_student'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'class="nav-link-tab">Dashboard</a>')
        self.assertNotContains(response, 'class="nav-link-tab">Faculty</a>')
        self.assertNotContains(response, 'class="nav-link-tab">Syllabus</a>')
        self.assertNotContains(response, 'class="nav-link-tab">Students</a>')
        self.assertNotContains(response, 'class="nav-link-tab">Gallery</a>')
        self.assertContains(response, '>Logout</a>')

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_add_student_rejects_unknown_caste_category(self):
        response = self.client.post(reverse('dashboard:add_student'), {
            'ht_no': '22ITCASTE001',
            'student_name': 'Category Validation Student',
            'category': 'INVALID-CATEGORY',
        })

        self.assertRedirects(response, reverse('dashboard:add_student'))
        self.assertFalse(Student.objects.filter(ht_no='22ITCASTE001').exists())

    def test_resolve_faculty_photo_for_pdf_uses_file_field(self):
        faculty = Faculty.objects.create(
            staff_name='Photo Faculty',
            employee_code='PHOTO9001',
            department='IT',
            designation='Assistant Professor',
            photo=SimpleUploadedFile(
                'photo.jpg',
                make_test_image_bytes(),
                content_type='image/jpeg',
            ),
        )

        data_uri, local_path, temp_paths, source = dashboard_views.resolve_faculty_photo_for_pdf(faculty)

        self.assertTrue(data_uri.startswith('data:image/jpeg;base64,'))
        self.assertTrue(Path(local_path).exists())
        self.assertEqual(temp_paths, [])
        self.assertEqual(source, 'photo_field_path')

    def test_resolve_faculty_photo_for_pdf_falls_back_to_media_file_by_employee_code(self):
        faculty = Faculty.objects.create(
            staff_name='Fallback Faculty',
            employee_code='PHOTO9002',
            department='IT',
            designation='Assistant Professor',
        )

        with tempfile.TemporaryDirectory() as temp_media_root:
            photo_dir = Path(temp_media_root) / 'faculty_photos'
            photo_dir.mkdir(parents=True, exist_ok=True)
            fallback_path = photo_dir / 'PHOTO9002.jpg'
            fallback_path.write_bytes(make_test_image_bytes())

            with override_settings(MEDIA_ROOT=temp_media_root):
                data_uri, local_path, temp_paths, source = dashboard_views.resolve_faculty_photo_for_pdf(faculty)

        self.assertTrue(data_uri.startswith('data:image/jpeg;base64,'))
        self.assertEqual(Path(local_path), fallback_path)
        self.assertEqual(temp_paths, [])
        self.assertEqual(source, 'media_employee_code_fallback')

    def test_reportlab_faculty_fallback_embeds_photo_when_available(self):
        faculty = Faculty.objects.create(
            staff_name='Fallback PDF Faculty',
            employee_code='PHOTO9003',
            department='IT',
            designation='Assistant Professor',
            photo=SimpleUploadedFile(
                'fallback-photo.jpg',
                make_test_image_bytes(),
                content_type='image/jpeg',
            ),
        )

        pdf_bytes = dashboard_views._build_reportlab_faculty_pdf(faculty)
        reader = PdfReader(io.BytesIO(pdf_bytes))
        resources = reader.pages[0]['/Resources']

        self.assertIn('/XObject', resources)

    def test_faculty_dashboard_shows_gallery_and_resolved_faculty_photo(self):
        user = get_user_model().objects.create_user(
            username='faculty-dashboard-user',
            email='faculty-dashboard-user@example.com',
            password='secret123',
        )
        self.client.force_login(user)

        faculty = Faculty.objects.create(
            staff_name='Dashboard Faculty',
            employee_code='PHOTO9004',
            department='IT',
            designation='Assistant Professor',
        )

        with tempfile.TemporaryDirectory() as temp_media_root:
            photo_dir = Path(temp_media_root) / 'faculty_photos'
            photo_dir.mkdir(parents=True, exist_ok=True)
            (photo_dir / 'PHOTO9004.jpg').write_bytes(make_test_image_bytes())

            with override_settings(MEDIA_ROOT=temp_media_root):
                response = self.client.get(
                    reverse('dashboard:faculty') + f'?id={faculty.id}',
                    secure=True,
                )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Gallery')
        self.assertContains(response, 'data:image/jpeg;base64,')

    def test_gallery_page_shows_gallery_content(self):
        user = get_user_model().objects.create_user(
            username='gallery-user',
            email='gallery-user@example.com',
            password='secret123',
        )
        self.client.force_login(user)

        response = self.client.get(reverse('dashboard:gallery'), secure=True)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Gallery')
        self.assertContains(response, 'CONNECT HACKATHON 2026')
        self.assertContains(response, 'ITECH-2K26')

    @patch('dashboard.views.is_cloudinary_configured', return_value=True)
    @patch('dashboard.views.requests.get')
    @patch('dashboard.views.try_cloudinary_private_download')
    @patch('dashboard.views.cloudinary.api.resource')
    def test_download_remote_asset_retries_cloudinary_raw_public_id_with_extension(
        self,
        mock_cloudinary_resource,
        mock_private_download,
        mock_requests_get,
        _mock_cloudinary_enabled,
    ):
        cloudinary_url = (
            'https://res.cloudinary.com/demo/raw/upload/v1778072713/'
            'faculty_documents/7001/research_proofs/research_proof_7001_1.pdf'
        )
        private_response = Mock(
            status_code=200,
            headers={'content-type': 'application/pdf'},
            content=make_test_pdf_bytes('Research Proof'),
        )

        mock_cloudinary_resource.side_effect = Exception('not found')
        mock_requests_get.return_value = Mock(status_code=401, headers={}, content=b'')

        def fake_private_download(public_id, headers=None):
            if public_id.endswith('.pdf'):
                return private_response
            return None

        mock_private_download.side_effect = fake_private_download

        downloaded_path, is_pdf = dashboard_views.download_remote_asset(cloudinary_url)

        try:
            self.assertTrue(is_pdf)
            self.assertIsNotNone(downloaded_path)
            self.assertTrue(Path(downloaded_path).exists())
            self.assertEqual(Path(downloaded_path).suffix.lower(), '.pdf')
        finally:
            if downloaded_path and Path(downloaded_path).exists():
                Path(downloaded_path).unlink()

        mock_private_download.assert_any_call(
            'faculty_documents/7001/research_proofs/research_proof_7001_1.pdf'
        )

    @patch('dashboard.views.pdfkit', new=None)
    @patch('dashboard.views.is_cloudinary_configured', return_value=True)
    @patch('dashboard.views.cloudinary.uploader.upload')
    @patch('dashboard.views.download_remote_asset')
    @patch('dashboard.views.requests.get')
    def test_generate_student_pdf_merges_certificate_url_into_cloudinary_pdf(
        self,
        mock_requests_get,
        mock_download_remote_asset,
        mock_upload,
        _mock_cloudinary_enabled,
    ):
        mock_requests_get.return_value.status_code = 403
        mock_requests_get.return_value.headers = {}
        mock_requests_get.return_value.content = b''

        def fake_download_remote_asset(url, default_suffix='.pdf'):
            self.assertEqual(url, 'https://example.com/certificate.pdf')
            temp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
            temp_pdf.write(make_test_pdf_bytes('Student Certificate'))
            temp_pdf.close()
            return temp_pdf.name, True

        uploaded_page_counts = []

        def fake_upload(file_path, *args, **kwargs):
            uploaded_page_counts.append(len(PdfReader(file_path).pages))
            return {
                'secure_url': 'https://example.com/student_merged.pdf',
                'public_id': kwargs['public_id'],
                'resource_type': kwargs.get('resource_type', 'raw'),
            }

        mock_download_remote_asset.side_effect = fake_download_remote_asset
        mock_upload.side_effect = fake_upload

        student = Student.objects.create(
            ht_no='23C11A9999',
            student_name='Student Merge Test',
            cert_achieve_url='https://example.com/certificate.pdf',
        )

        pdf_url = dashboard_views.generate_student_pdf(student)

        self.assertEqual(pdf_url, 'https://example.com/student_merged.pdf')
        self.assertEqual(len(uploaded_page_counts), 1)
        self.assertGreaterEqual(uploaded_page_counts[0], 2)
        mock_download_remote_asset.assert_called_once_with(
            'https://example.com/certificate.pdf',
            default_suffix='.jpg',
        )

        student.refresh_from_db()
        self.assertEqual(student.pdf_url, 'https://example.com/student_merged.pdf')
        self.assertTrue(student.pdf_generated)

    @patch('dashboard.views.generate_student_profile_pdf', return_value='https://example.com/student.pdf')
    @patch('dashboard.views.is_cloudinary_configured', return_value=False)
    def test_add_student_persists_additional_certificate_uploads(
        self,
        _mock_cloudinary_enabled,
        _mock_generate_student_pdf,
    ):
        with tempfile.TemporaryDirectory() as temp_media_root:
            response = None
            with override_settings(MEDIA_ROOT=temp_media_root):
                response = self.client.post(
                    reverse('dashboard:add_student'),
                    data={
                        'ht_no': '23C11A5555',
                        'student_name': 'Additional Certificate Student',
                        'admission_type': 'EAMCET',
                        'year': '2',
                        'sem': '1',
                        'additional_cert_type_1': 'achievement',
                        'additional_cert_title_1': 'Hackathon Winner',
                        'additional_cert_file_1': SimpleUploadedFile(
                            'achievement.pdf',
                            make_test_pdf_bytes('Achievement'),
                            content_type='application/pdf',
                        ),
                    },
                    secure=True,
                )

            self.assertIn(response.status_code, {301, 302})

        student = Student.objects.get(ht_no='23C11A5555')
        self.assertTrue(bool(student.cert_achieve))
        self.assertFalse(student.cert_achieve_url)

    @patch('dashboard.views.generate_student_profile_pdf', return_value='https://example.com/student-with-assets.pdf')
    @patch('dashboard.views.is_cloudinary_configured', return_value=False)
    def test_add_student_passes_uploaded_photo_and_certificate_overrides_to_pdf_generation(
        self,
        _mock_cloudinary_enabled,
        mock_generate_student_pdf,
    ):
        with tempfile.TemporaryDirectory() as temp_media_root:
            with override_settings(MEDIA_ROOT=temp_media_root):
                response = self.client.post(
                    reverse('dashboard:add_student'),
                    data={
                        'ht_no': '23C11A5556',
                        'student_name': 'PDF Asset Student',
                        'admission_type': 'EAMCET',
                        'year': '2',
                        'sem': '1',
                        'photo': SimpleUploadedFile(
                            'student-photo.jpg',
                            make_test_image_bytes(),
                            content_type='image/jpeg',
                        ),
                        'cert_achieve': SimpleUploadedFile(
                            'achievement.pdf',
                            make_test_pdf_bytes('Achievement'),
                            content_type='application/pdf',
                        ),
                    },
                    secure=True,
                )

        self.assertIn(response.status_code, {301, 302})
        self.assertTrue(mock_generate_student_pdf.called)
        _, kwargs = mock_generate_student_pdf.call_args
        self.assertTrue(kwargs['photo_override_path'])
        self.assertEqual(len(kwargs['certificate_override_assets']), 1)
        self.assertEqual(kwargs['certificate_override_assets'][0]['field_name'], 'cert_achieve')
        self.assertTrue(kwargs['certificate_override_assets'][0]['is_pdf'])

    def test_student_photo_redirect_normalizes_scheme_less_urls(self):
        student = Student.objects.create(
            ht_no='23C11A7777',
            student_name='URL Normalization Student',
            photo_url='res.cloudinary.com/demo/image/upload/v1/student/sample.jpg',
        )

        response = self.client.get(
            reverse('dashboard:student_photo_redirect', args=[student.id]),
            secure=True,
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response['Location'],
            'https://res.cloudinary.com/demo/image/upload/v1/student/sample.jpg',
        )

    def test_student_photo_redirect_falls_back_to_latest_cloudinary_upload(self):
        student = Student.objects.create(
            ht_no='23C11A7778',
            student_name='History Photo Student',
        )
        CloudinaryUpload.objects.create(
            student=student,
            upload_type='photo',
            cloudinary_url='https://example.com/student-history-photo.jpg',
            public_id='student-history-photo',
            resource_type='image',
        )

        response = self.client.get(
            reverse('dashboard:student_photo_redirect', args=[student.id]),
            secure=True,
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], 'https://example.com/student-history-photo.jpg')

    def test_student_photo_redirect_prefers_local_photo_over_stale_photo_url(self):
        with tempfile.TemporaryDirectory() as temp_media_root:
            with override_settings(MEDIA_ROOT=temp_media_root, MEDIA_URL='/media/'):
                student = Student.objects.create(
                    ht_no='23C11A7778L',
                    student_name='Local Photo Student',
                    photo_url='https://example.com/stale-photo.jpg',
                    photo=SimpleUploadedFile(
                        'local-student-photo.jpg',
                        make_test_image_bytes(),
                        content_type='image/jpeg',
                    ),
                )

                response = self.client.get(
                    reverse('dashboard:student_photo_redirect', args=[student.id]),
                    secure=True,
                )

        self.assertEqual(response.status_code, 302)
        self.assertIn('/media/student_photos/local-student-photo', response['Location'])

    @patch('dashboard.views.download_remote_asset')
    def test_resolve_student_photo_for_pdf_falls_back_to_latest_cloudinary_upload(self, mock_download_remote_asset):
        student = Student.objects.create(
            ht_no='23C11A7779',
            student_name='PDF History Photo Student',
        )
        CloudinaryUpload.objects.create(
            student=student,
            upload_type='photo',
            cloudinary_url='https://example.com/student-pdf-history-photo.jpg',
            public_id='student-pdf-history-photo',
            resource_type='image',
        )

        with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as temp_photo:
            temp_photo.write(make_test_image_bytes())
            temp_photo_path = temp_photo.name

        mock_download_remote_asset.return_value = (temp_photo_path, False)

        try:
            photo_uri, local_path, temp_paths, source = dashboard_views.resolve_student_photo_for_pdf(student)
        finally:
            if Path(temp_photo_path).exists():
                Path(temp_photo_path).unlink()

        self.assertTrue(photo_uri.startswith('data:image/') or photo_uri.startswith('file:///'))
        self.assertEqual(local_path, temp_photo_path)
        self.assertEqual(temp_paths, [temp_photo_path])
        self.assertEqual(source, 'cloudinary_upload_history')

    @patch('dashboard.views.download_remote_asset')
    def test_view_student_pdf_streams_cloudinary_pdf_through_app_route(self, mock_download_remote_asset):
        admin_user = get_user_model().objects.create_user(
            username='pdf-admin',
            email='pdf-admin@example.com',
            password='secret123',
        )
        self.client.force_login(admin_user)

        student = Student.objects.create(
            ht_no='23C11A7780',
            student_name='PDF Stream Student',
            pdf_url='https://example.com/student.pdf',
        )

        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp_pdf:
            temp_pdf.write(make_test_pdf_bytes('Student PDF'))
            temp_pdf_path = temp_pdf.name

        mock_download_remote_asset.return_value = (temp_pdf_path, True)

        response = self.client.get(
            reverse('dashboard:view_student_pdf', args=[student.id]),
            secure=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn('inline;', response['Content-Disposition'])

    @patch('dashboard.views.generate_student_profile_pdf_bytes', return_value=make_test_pdf_bytes('Regenerated Student PDF'))
    @patch('dashboard.views.download_remote_asset', return_value=(None, False))
    def test_view_student_pdf_regenerates_when_saved_pdf_url_is_stale(
        self,
        _mock_download_remote_asset,
        mock_generate_student_pdf,
    ):
        admin_user = get_user_model().objects.create_user(
            username='pdf-regenerate-admin',
            email='pdf-regenerate-admin@example.com',
            password='secret123',
        )
        self.client.force_login(admin_user)

        student = Student.objects.create(
            ht_no='23C11A7780R',
            student_name='Stale Student PDF',
            pdf_url='https://example.com/stale-student.pdf',
        )

        response = self.client.get(
            reverse('dashboard:view_student_pdf', args=[student.id]),
            secure=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        mock_generate_student_pdf.assert_called_once_with(student)

    @patch('dashboard.views.download_remote_asset', return_value=(None, False))
    @patch('dashboard.views.is_cloudinary_configured', return_value=False)
    def test_generate_student_pdf_uses_saved_file_fields_when_url_fields_are_stale(
        self,
        _mock_cloudinary_enabled,
        _mock_download_remote_asset,
    ):
        student = Student.objects.create(
            ht_no='23C11A7790',
            student_name='Durable Asset Student',
            photo=SimpleUploadedFile(
                'durable-photo.jpg',
                make_test_image_bytes(),
                content_type='image/jpeg',
            ),
            photo_url='https://example.com/stale-photo.jpg',
            cert_achieve=SimpleUploadedFile(
                'durable-achievement.pdf',
                make_test_pdf_bytes('Durable Achievement'),
                content_type='application/pdf',
            ),
            cert_achieve_url='https://example.com/stale-achievement.pdf',
        )

        pdf_bytes = dashboard_views.generate_student_pdf(student, return_bytes=True)
        student.refresh_from_db()

        reader = PdfReader(io.BytesIO(pdf_bytes))
        combined_text = '\n'.join((page.extract_text() or '') for page in reader.pages[:2])

        self.assertGreaterEqual(len(reader.pages), 3)
        self.assertNotIn('NO PHOTO', combined_text)
        self.assertTrue(bool(student.pdf_file))

    @patch('dashboard.views.generate_student_profile_pdf_bytes', return_value=make_test_pdf_bytes('Generated Student PDF'))
    def test_demo_student_session_can_generate_student_pdf(self, _mock_generate_student_pdf):
        student = Student.objects.create(
            ht_no='23C11A7781',
            student_name='Demo Session Student',
        )

        session = self.client.session
        session['student_logged_in'] = True
        session['student_username'] = 'anrkitstudent'
        session.save()

        response = self.client.get(
            reverse('dashboard:generate_student_pdf', args=[student.id]),
            secure=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')

    def test_students_data_filters_to_logged_in_student_record(self):
        own_student = Student.objects.create(
            ht_no='23C11A7782',
            student_name='Own Student',
        )
        Student.objects.create(
            ht_no='23C11A7783',
            student_name='Other Student',
        )

        session = self.client.session
        session['student_logged_in'] = True
        session['student_username'] = own_student.ht_no
        session['student_ht_no'] = own_student.ht_no
        session['student_id'] = own_student.id
        session.save()

        response = self.client.get(reverse('dashboard:students'), secure=True)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, own_student.ht_no)
        self.assertNotContains(response, '23C11A7783')

    def test_student_dashboard_uses_student_photo_redirect_for_profile_box(self):
        student = Student.objects.create(
            ht_no='23C11A7784',
            student_name='Dashboard Photo Student',
            photo_url='https://example.com/student-photo.jpg',
        )

        session = self.client.session
        session['student_logged_in'] = True
        session['student_username'] = student.ht_no
        session['student_ht_no'] = student.ht_no
        session['student_id'] = student.id
        session.save()

        response = self.client.get(reverse('dashboard:student_dashboard_view'), secure=True)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            reverse('dashboard:student_photo_redirect', args=[student.id]),
        )

    def test_students_data_uses_student_photo_redirect_even_without_photo_fields(self):
        admin_user = get_user_model().objects.create_user(
            username='students-list-admin',
            email='students-list-admin@example.com',
            password='secret123',
        )
        self.client.force_login(admin_user)

        student = Student.objects.create(
            ht_no='23C11A7784H',
            student_name='History Only Photo Student',
        )
        CloudinaryUpload.objects.create(
            student=student,
            upload_type='photo',
            cloudinary_url='https://example.com/student-history-only-photo.jpg',
            public_id='student-history-only-photo',
            resource_type='image',
        )

        response = self.client.get(reverse('dashboard:students'), secure=True)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            reverse('dashboard:student_photo_redirect', args=[student.id]),
        )

    @patch('dashboard.views.generate_student_profile_pdf', return_value='https://example.com/student.pdf')
    @patch('dashboard.views.is_cloudinary_configured', return_value=True)
    @patch('dashboard.views.cloudinary.uploader.upload')
    def test_add_student_cloudinary_assets_display_on_detail_page(
        self,
        mock_upload,
        _mock_cloudinary_enabled,
        _mock_generate_student_pdf,
    ):
        admin_user = get_user_model().objects.create_user(
            username='student-admin',
            email='student-admin@example.com',
            password='secret123',
        )
        self.client.force_login(admin_user)

        def fake_upload(uploaded_file, *args, **kwargs):
            folder = kwargs['folder']
            public_id = kwargs['public_id']
            resource_type = kwargs.get('resource_type', 'auto')
            return {
                'secure_url': f'https://example.com/{folder}/{public_id}',
                'public_id': public_id,
                'resource_type': resource_type,
            }

        mock_upload.side_effect = fake_upload

        response = self.client.post(
            reverse('dashboard:add_student'),
            data={
                'ht_no': '23C11A6001',
                'student_name': 'Cloudinary Student',
                'admission_type': 'EAMCET',
                'year': '2',
                'sem': '1',
                'photo': SimpleUploadedFile(
                    'student-photo.jpg',
                    make_test_image_bytes(),
                    content_type='image/jpeg',
                ),
                'cert_achieve': SimpleUploadedFile(
                    'achievement.pdf',
                    make_test_pdf_bytes('Achievement'),
                    content_type='application/pdf',
                ),
            },
            secure=True,
        )

        self.assertIn(response.status_code, {301, 302})

        student = Student.objects.get(ht_no='23C11A6001')
        self.assertTrue(student.photo_url.startswith('https://example.com/student_documents/photos/'))
        self.assertTrue(student.cert_achieve_url.startswith('https://example.com/student_documents/achievement/'))
        self.assertTrue(bool(student.photo))
        self.assertTrue(bool(student.cert_achieve))
        self.assertTrue(
            CloudinaryUpload.objects.filter(student=student, upload_type='photo').exists()
        )
        self.assertTrue(
            CloudinaryUpload.objects.filter(student=student, upload_type='cert_achieve').exists()
        )

        photo_response = self.client.get(
            reverse('dashboard:student_photo_redirect', args=[student.id]),
            secure=True,
        )
        self.assertEqual(photo_response.status_code, 302)
        self.assertEqual(photo_response['Location'], student.photo_url)

        detail_response = self.client.get(
            reverse('dashboard:student_detail', args=[student.id]),
            secure=True,
        )
        self.assertEqual(detail_response.status_code, 200)
        self.assertNotContains(detail_response, 'No Photo')
        self.assertNotContains(detail_response, 'No documents uploaded.')
        self.assertContains(detail_response, 'View Document')

    @patch('dashboard.views.is_cloudinary_configured', return_value=True)
    @patch('dashboard.views.cloudinary.uploader.upload')
    def test_merge_student_certificates_uploads_pdf_and_redirects(
        self,
        mock_upload,
        _mock_cloudinary_enabled,
    ):
        admin_user = get_user_model().objects.create_user(
            username='merge-admin',
            email='merge-admin@example.com',
            password='secret123',
        )
        self.client.force_login(admin_user)

        student = Student.objects.create(
            ht_no='23C11A6002',
            student_name='Merge Student',
            photo=SimpleUploadedFile(
                'student-photo.jpg',
                make_test_image_bytes(),
                content_type='image/jpeg',
            ),
            cert_achieve=SimpleUploadedFile(
                'achievement.pdf',
                make_test_pdf_bytes('Achievement'),
                content_type='application/pdf',
            ),
        )

        mock_upload.return_value = {
            'secure_url': 'https://example.com/merged-student.pdf',
            'public_id': 'merged_student_23C11A6002',
            'resource_type': 'raw',
        }

        response = self.client.get(
            reverse('dashboard:merge_student_certificates', args=[student.id]),
            secure=True,
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('dashboard:student_detail', args=[student.id]))
        self.assertTrue(mock_upload.called)
        self.assertTrue(
            CloudinaryUpload.objects.filter(
                student=student,
                upload_type='merged_student_certificates',
                cloudinary_url='https://example.com/merged-student.pdf',
            ).exists()
        )

    @patch('dashboard.views.is_cloudinary_configured', return_value=True)
    @patch('dashboard.views.cloudinary.uploader.upload')
    @patch('dashboard.views.download_remote_asset')
    def test_merge_student_certificates_uses_photo_upload_history_when_photo_fields_are_empty(
        self,
        mock_download_remote_asset,
        mock_upload,
        _mock_cloudinary_enabled,
    ):
        admin_user = get_user_model().objects.create_user(
            username='merge-history-admin',
            email='merge-history-admin@example.com',
            password='secret123',
        )
        self.client.force_login(admin_user)

        student = Student.objects.create(
            ht_no='23C11A6003',
            student_name='Merge History Student',
        )
        CloudinaryUpload.objects.create(
            student=student,
            upload_type='photo',
            cloudinary_url='https://example.com/history-photo.jpg',
            public_id='history-photo',
            resource_type='image',
        )

        with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as temp_photo:
            temp_photo.write(make_test_image_bytes())
            temp_photo_path = temp_photo.name

        mock_download_remote_asset.return_value = (temp_photo_path, False)
        mock_upload.return_value = {
            'secure_url': 'https://example.com/merged-history-student.pdf',
            'public_id': 'merged_student_23C11A6003',
            'resource_type': 'raw',
        }

        try:
            response = self.client.get(
                reverse('dashboard:merge_student_certificates', args=[student.id]),
                secure=True,
            )
        finally:
            if Path(temp_photo_path).exists():
                Path(temp_photo_path).unlink()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('dashboard:student_detail', args=[student.id]))
        self.assertTrue(mock_upload.called)

    @patch('dashboard.views.pdfkit', new=None)
    @patch('dashboard.views.is_cloudinary_configured', return_value=True)
    @patch('dashboard.views.cloudinary.uploader.upload')
    @patch('dashboard.views.requests.get')
    def test_generate_student_pdf_uses_uploaded_overrides_when_remote_assets_fail(
        self,
        mock_requests_get,
        mock_upload,
        _mock_cloudinary_enabled,
    ):
        mock_requests_get.return_value.status_code = 403
        mock_requests_get.return_value.headers = {}
        mock_requests_get.return_value.content = b''

        uploaded_page_counts = []

        def fake_upload(file_path, *args, **kwargs):
            uploaded_page_counts.append(len(PdfReader(file_path).pages))
            return {
                'secure_url': 'https://example.com/student_override_merged.pdf',
                'public_id': kwargs['public_id'],
                'resource_type': kwargs.get('resource_type', 'raw'),
            }

        mock_upload.side_effect = fake_upload

        with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as photo_tmp:
            photo_tmp.write(make_test_image_bytes())
            photo_path = photo_tmp.name
        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as cert_tmp:
            cert_tmp.write(make_test_pdf_bytes('Override Certificate'))
            cert_path = cert_tmp.name

        student = Student.objects.create(
            ht_no='23C11A7001',
            student_name='Override Merge Student',
            photo_url='https://example.com/photo.jpg',
            cert_achieve_url='https://example.com/certificate.pdf',
        )

        try:
            pdf_url = dashboard_views.generate_student_pdf(
                student,
                photo_override_path=photo_path,
                certificate_override_assets=[
                    {
                        'field_name': 'cert_achieve',
                        'path': cert_path,
                        'is_pdf': True,
                    }
                ],
            )
        finally:
            for temp_path in (photo_path, cert_path):
                if Path(temp_path).exists():
                    Path(temp_path).unlink()

        self.assertEqual(pdf_url, 'https://example.com/student_override_merged.pdf')
        self.assertEqual(len(uploaded_page_counts), 1)
        self.assertGreater(uploaded_page_counts[0], 2)

    @patch('dashboard.views.generate_student_profile_pdf', return_value='https://example.com/student-edited.pdf')
    @patch('dashboard.views.is_cloudinary_configured', return_value=False)
    def test_edit_student_regenerates_pdf_after_uploaded_changes(
        self,
        _mock_cloudinary_enabled,
        mock_generate_student_pdf,
    ):
        student = Student.objects.create(
            ht_no='23C11A8001',
            student_name='Edit Student',
        )
        user = get_user_model().objects.create_user(
            username='edit-student-admin',
            email='edit-student-admin@example.com',
            password='secret123',
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse('dashboard:edit_student', args=[student.id]),
            data={
                'ht_no': student.ht_no,
                'student_name': student.student_name,
                'nationality': 'Indian',
                'photo': SimpleUploadedFile(
                    'edit-photo.jpg',
                    make_test_image_bytes(),
                    content_type='image/jpeg',
                ),
                'cert_achieve': SimpleUploadedFile(
                    'edit-achievement.pdf',
                    make_test_pdf_bytes('Edit Achievement'),
                    content_type='application/pdf',
                ),
            },
            secure=True,
        )

        self.assertIn(response.status_code, {301, 302})
        self.assertTrue(mock_generate_student_pdf.called)
        _, kwargs = mock_generate_student_pdf.call_args
        self.assertTrue(kwargs['photo_override_path'])
        self.assertEqual(len(kwargs['certificate_override_assets']), 1)

    @patch('dashboard.views.generate_faculty_pdf', return_value=HttpResponse(b'%PDF-1.4 test'))
    @patch('dashboard.views.is_cloudinary_configured', return_value=True)
    @patch('dashboard.views.cloudinary.uploader.upload')
    def test_add_faculty_handles_non_contiguous_multi_upload_indexes(
        self,
        mock_upload,
        _mock_cloudinary_enabled,
        _mock_generate_pdf,
    ):
        user = get_user_model().objects.create_user(
            username='tester',
            email='tester@example.com',
            password='secret123',
        )
        self.client.force_login(user)

        def fake_upload(_uploaded_file, *args, **kwargs):
            public_id = kwargs['public_id']
            resource_type = kwargs.get('resource_type', 'auto')
            return {
                'secure_url': f'https://example.com/{public_id}',
                'public_id': public_id,
                'resource_type': resource_type,
            }

        mock_upload.side_effect = fake_upload

        response = self.client.post(
            reverse('dashboard:add_faculty'),
            data={
                'staff_name': 'Test Faculty',
                'employee_code': 'T9001',
                'father_name': 'Father Name',
                'mother_name': 'Mother Name',
                'gender': 'Male',
                'mobile': '9999999999',
                'email': 'faculty@example.com',
                'department': 'IT',
                'designation': 'Assistant Professor',
                'jntuh_id': 'JNTUH-T9001',
                'ssc_percent': '0',
                'inter_percent': '0',
                'ug_percentage': '0',
                'pg_percentage': '0',
                'research_publications_json': json.dumps([
                    {
                        'research_type': 'journal',
                        'title': 'Proof Linked Publication',
                        'authors': 'Author One',
                        'academic_year': '2023-2024',
                        'publication_year': 2024,
                        'journal_name': 'Journal of Testing',
                        'status': 'published',
                    }
                ]),
                'btech_projects_json': '[]',
                'results_json': '[]',
                'fdp_entries_json': json.dumps([
                    {
                        'fdp_type': 'fdp',
                        'title': 'Agentic AI Workshop',
                        'academic_year': '2024-2025',
                        'from_date': '2024-06-01',
                        'to_date': '2024-06-02',
                    }
                ]),
                'research_proofs_data': json.dumps([
                    {'academic_year': '2023-2024', 'file_name': 'research-proof.pdf'}
                ]),
                'fdp_certificates_data': json.dumps([
                    {'academic_year': '2024-2025', 'file_name': 'fdp-cert.pdf'}
                ]),
                'other_documents_data': '[]',
                'research_proof_files_2': SimpleUploadedFile(
                    'research-proof.pdf',
                    b'%PDF-1.4 research proof',
                    content_type='application/pdf',
                ),
                'fdp_cert_files_2': SimpleUploadedFile(
                    'fdp-cert.pdf',
                    b'%PDF-1.4 fdp certificate',
                    content_type='application/pdf',
                ),
            },
        )

        self.assertEqual(response.status_code, 302)

        faculty = Faculty.objects.get(employee_code='T9001')
        publication = ResearchPublication.objects.get(faculty=faculty)
        fdp = FDP.objects.get(faculty=faculty)

        self.assertEqual(
            faculty.research_proof_url,
            'https://example.com/research_proof_T9001_2',
        )
        self.assertEqual(faculty.research_proof_academic_year, '2023-2024')
        self.assertEqual(
            publication.proof_document_url,
            'https://example.com/research_proof_T9001_2',
        )

        self.assertEqual(
            faculty.fdp_certificate_url,
            'https://example.com/fdp_cert_T9001_2',
        )
        self.assertEqual(faculty.fdp_certificate_academic_year, '2024-2025')
        self.assertEqual(
            fdp.certificate_url,
            'https://example.com/fdp_cert_T9001_2',
        )

        self.assertTrue(
            CloudinaryUpload.objects.filter(
                faculty=faculty,
                upload_type='research_proof',
                cloudinary_url='https://example.com/research_proof_T9001_2',
            ).exists()
        )
        self.assertTrue(
            CloudinaryUpload.objects.filter(
                faculty=faculty,
                upload_type='fdp_certificate',
                cloudinary_url='https://example.com/fdp_cert_T9001_2',
            ).exists()
        )

    def test_merge_certificates_with_pdf_bytes_merges_faculty_related_assets(self):
        with tempfile.TemporaryDirectory() as temp_media_root:
            with override_settings(MEDIA_ROOT=temp_media_root):
                faculty = Faculty.objects.create(
                    staff_name='Merged Faculty',
                    employee_code='F9002',
                    department='IT',
                    designation='Assistant Professor',
                    photo=SimpleUploadedFile(
                        'faculty-photo.jpg',
                        make_test_image_bytes(),
                        content_type='image/jpeg',
                    ),
                    other_documents=SimpleUploadedFile(
                        'other-doc.pdf',
                        make_test_pdf_bytes('Other Document'),
                        content_type='application/pdf',
                    ),
                )
                Certificate.objects.create(
                    faculty=faculty,
                    certificate_type='NPTEL',
                    certificate_file=SimpleUploadedFile(
                        'nptel.pdf',
                        make_test_pdf_bytes('Certificate Record'),
                        content_type='application/pdf',
                    ),
                )
                ResearchPublication.objects.create(
                    faculty=faculty,
                    research_type='journal',
                    title='Merged Research Publication',
                    publication_year=2024,
                    proof_document=SimpleUploadedFile(
                        'research-proof.pdf',
                        make_test_pdf_bytes('Research Proof'),
                        content_type='application/pdf',
                    ),
                )
                FDP.objects.create(
                    faculty=faculty,
                    fdp_type='fdp',
                    title='Merged FDP',
                    from_date=date(2024, 6, 1),
                    to_date=date(2024, 6, 2),
                    certificate=SimpleUploadedFile(
                        'fdp-proof.pdf',
                        make_test_pdf_bytes('FDP Proof'),
                        content_type='application/pdf',
                    ),
                )

                merged_pdf = dashboard_views.merge_certificates_with_pdf_bytes(
                    make_test_pdf_bytes('Faculty Profile'),
                    faculty,
                )

        self.assertIsNotNone(merged_pdf)
        self.assertGreaterEqual(len(PdfReader(io.BytesIO(merged_pdf)).pages), 5)

    @patch('dashboard.views.download_remote_asset')
    def test_merge_certificates_with_pdf_bytes_uses_faculty_upload_history_for_fdp_and_research(self, mock_download_remote_asset):
        def fake_download(url, default_suffix='.pdf'):
            label = 'Generic Upload'
            if 'fdp-history' in url:
                label = 'FDP Upload History'
            elif 'research-history' in url:
                label = 'Research Upload History'
            with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp_pdf:
                temp_pdf.write(make_test_pdf_bytes(label))
                return temp_pdf.name, True

        mock_download_remote_asset.side_effect = fake_download

        faculty = Faculty.objects.create(
            staff_name='History Merge Faculty',
            employee_code='F9002H',
            department='IT',
            designation='Assistant Professor',
        )
        FDP.objects.create(
            faculty=faculty,
            fdp_type='fdp',
            title='History FDP',
            from_date=date(2024, 7, 1),
            to_date=date(2024, 7, 2),
        )
        ResearchPublication.objects.create(
            faculty=faculty,
            research_type='journal',
            title='History Research',
            publication_year=2024,
        )
        CloudinaryUpload.objects.create(
            faculty=faculty,
            upload_type='fdp_certificate',
            cloudinary_url='https://example.com/fdp-history.pdf',
            public_id='fdp-history',
            resource_type='raw',
        )
        CloudinaryUpload.objects.create(
            faculty=faculty,
            upload_type='research_proof',
            cloudinary_url='https://example.com/research-history.pdf',
            public_id='research-history',
            resource_type='raw',
        )

        merged_pdf = dashboard_views.merge_certificates_with_pdf_bytes(
            make_test_pdf_bytes('Faculty Profile'),
            faculty,
        )

        self.assertIsNotNone(merged_pdf)
        self.assertGreaterEqual(len(PdfReader(io.BytesIO(merged_pdf)).pages), 3)

    @patch('dashboard.views.download_remote_asset')
    def test_merge_certificates_with_pdf_bytes_deduplicates_shared_research_and_fdp_uploads(self, mock_download_remote_asset):
        def fake_download(url, default_suffix='.pdf'):
            label = 'Generic Upload'
            if 'shared-fdp' in url:
                label = 'FDP Shared Upload'
            elif 'shared-research' in url:
                label = 'Research Shared Upload'
            with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp_pdf:
                temp_pdf.write(make_test_pdf_bytes(label))
                return temp_pdf.name, True

        mock_download_remote_asset.side_effect = fake_download

        faculty = Faculty.objects.create(
            staff_name='Shared Upload Faculty',
            employee_code='F9002D',
            department='IT',
            designation='Assistant Professor',
            fdp_certificate_url='https://example.com/shared-fdp.pdf',
            research_proof_url='https://example.com/shared-research.pdf',
        )
        FDP.objects.create(
            faculty=faculty,
            fdp_type='fdp',
            title='Shared FDP',
            from_date=date(2024, 8, 1),
            to_date=date(2024, 8, 2),
            certificate_url='https://example.com/shared-fdp.pdf',
        )
        ResearchPublication.objects.create(
            faculty=faculty,
            research_type='journal',
            title='Shared Research',
            publication_year=2024,
            proof_document_url='https://example.com/shared-research.pdf',
        )

        merged_pdf = dashboard_views.merge_certificates_with_pdf_bytes(
            make_test_pdf_bytes('Faculty Profile'),
            faculty,
        )

        self.assertIsNotNone(merged_pdf)
        reader = PdfReader(io.BytesIO(merged_pdf))
        self.assertEqual(len(reader.pages), 3)

        combined_text = '\n'.join((page.extract_text() or '') for page in reader.pages)
        self.assertEqual(combined_text.count('Research Shared Upload'), 1)
        self.assertEqual(combined_text.count('FDP Shared Upload'), 1)

    @patch('dashboard.views.build_faculty_profile_pdf_bytes', return_value=make_test_pdf_bytes('Generated Faculty PDF'))
    @patch('dashboard.views.is_cloudinary_configured', return_value=False)
    def test_generate_faculty_pdf_route_persists_pdf_document(
        self,
        _mock_cloudinary_enabled,
        _mock_generate_faculty_pdf_bytes,
    ):
        user = get_user_model().objects.create_user(
            username='faculty-generator',
            email='faculty-generator@example.com',
            password='secret123',
        )
        self.client.force_login(user)

        faculty = Faculty.objects.create(
            staff_name='Faculty Generator',
            employee_code='F9003',
            department='IT',
            designation='Assistant Professor',
        )

        response = self.client.get(
            reverse('dashboard:generate_faculty_pdf', args=[faculty.id]),
            secure=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn('attachment;', response['Content-Disposition'])

        faculty.refresh_from_db()
        self.assertTrue(bool(faculty.pdf_document))

    @patch('dashboard.views.build_faculty_profile_pdf_bytes', return_value=make_test_pdf_bytes('Fresh Faculty PDF'))
    @patch('dashboard.views.is_cloudinary_configured', return_value=False)
    def test_faculty_pdf_view_regenerates_and_persists_pdf_document(
        self,
        _mock_cloudinary_enabled,
        mock_generate_faculty_pdf_bytes,
    ):
        user = get_user_model().objects.create_user(
            username='faculty-pdf-refresh',
            email='faculty-pdf-refresh@example.com',
            password='secret123',
        )
        self.client.force_login(user)

        faculty = Faculty.objects.create(
            staff_name='Faculty Refresh',
            employee_code='F9004',
            department='IT',
            designation='Assistant Professor',
        )

        response = self.client.get(
            reverse('dashboard:faculty_pdf', args=[faculty.id]),
            secure=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn('inline;', response['Content-Disposition'])
        mock_generate_faculty_pdf_bytes.assert_called_once_with(faculty)

        faculty.refresh_from_db()
        self.assertTrue(bool(faculty.pdf_document))

    @patch('dashboard.views.build_faculty_profile_pdf_bytes', side_effect=RuntimeError('fresh generation failed'))
    @patch('dashboard.views.download_remote_asset', side_effect=RuntimeError('stale cloudinary asset'))
    def test_faculty_pdf_view_and_download_fall_back_to_saved_pdf_document(
        self,
        _mock_download_remote_asset,
        _mock_generate_faculty_pdf_bytes,
    ):
        user = get_user_model().objects.create_user(
            username='faculty-pdf-viewer',
            email='faculty-pdf-viewer@example.com',
            password='secret123',
        )
        self.client.force_login(user)

        faculty = Faculty.objects.create(
            staff_name='Saved Faculty PDF',
            employee_code='F9005',
            department='IT',
            designation='Assistant Professor',
            cloudinary_pdf_url='https://example.com/faculty-stale.pdf',
        )
        faculty.pdf_document.save(
            'faculty_saved.pdf',
            ContentFile(make_test_pdf_bytes('Saved Faculty PDF')),
            save=True,
        )

        view_response = self.client.get(
            reverse('dashboard:faculty_pdf', args=[faculty.id]),
            secure=True,
        )
        download_response = self.client.get(
            reverse('dashboard:download_faculty_pdf', args=[faculty.id]),
            secure=True,
        )

        self.assertEqual(view_response.status_code, 200)
        self.assertEqual(view_response['Content-Type'], 'application/pdf')
        self.assertIn('inline;', view_response['Content-Disposition'])

        self.assertEqual(download_response.status_code, 200)
        self.assertEqual(download_response['Content-Type'], 'application/pdf')
        self.assertIn('attachment;', download_response['Content-Disposition'])


@override_settings(SECURE_SSL_REDIRECT=False)
class PhonePeProjectDownloadTests(TestCase):
    def setUp(self):
        session = self.client.session
        session['payment_test'] = True
        session.save()
        self.payment = ProjectDownloadPayment.objects.create(
            merchant_order_id='ECPRJ-TEST-ORDER',
            session_key=session.session_key,
            amount_paise=dashboard_views.PROJECT_DOWNLOAD_PRICE_PAISE,
            status='PENDING',
        )

    @patch('dashboard.views._phonepe_access_token', return_value='test-token')
    @patch('dashboard.views.requests.get')
    def test_completed_status_without_exact_order_and_amount_stays_locked(
        self,
        mock_get,
        _mock_token,
    ):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {'state': 'COMPLETED'}
        mock_get.return_value = response

        paid = dashboard_views._phonepe_verify_payment(self.payment)

        self.assertFalse(paid)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, 'PENDING')
        self.assertIsNone(self.payment.verified_at)

    @patch('dashboard.views._phonepe_access_token', return_value='test-token')
    @patch('dashboard.views.requests.get')
    def test_exact_completed_order_and_amount_unlocks_payment(self, mock_get, _mock_token):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            'merchantOrderId': self.payment.merchant_order_id,
            'state': 'COMPLETED',
            'amount': self.payment.amount_paise,
        }
        mock_get.return_value = response

        paid = dashboard_views._phonepe_verify_payment(self.payment)

        self.assertTrue(paid)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, 'COMPLETED')
        self.assertIsNotNone(self.payment.verified_at)

    @patch('dashboard.views._phonepe_verify_payment')
    def test_callback_rejects_invalid_authorization(self, mock_verify):
        with patch.dict(os.environ, {
            'PHONEPE_CALLBACK_USERNAME': 'callback-user',
            'PHONEPE_CALLBACK_PASSWORD': 'callback-password',
        }):
            response = self.client.post(
                reverse('dashboard:phonepe_payment_callback'),
                data=json.dumps({'payload': {'merchantOrderId': self.payment.merchant_order_id}}),
                content_type='application/json',
                HTTP_AUTHORIZATION='forged',
            )

        self.assertEqual(response.status_code, 401)
        mock_verify.assert_not_called()

    @patch('dashboard.views._phonepe_verify_payment', return_value=True)
    def test_authenticated_callback_rechecks_phonepe_status(self, mock_verify):
        username = 'callback-user'
        password = 'callback-password'
        authorization = hashlib.sha256(f'{username}:{password}'.encode('utf-8')).hexdigest()
        with patch.dict(os.environ, {
            'PHONEPE_CALLBACK_USERNAME': username,
            'PHONEPE_CALLBACK_PASSWORD': password,
        }):
            response = self.client.post(
                reverse('dashboard:phonepe_payment_callback'),
                data=json.dumps({'payload': {'merchantOrderId': self.payment.merchant_order_id}}),
                content_type='application/json',
                HTTP_AUTHORIZATION=authorization,
            )

        self.assertEqual(response.status_code, 204)
        mock_verify.assert_called_once()
        self.assertEqual(mock_verify.call_args.args[0].pk, self.payment.pk)

    @patch('dashboard.views._phonepe_verify_payment', return_value=False)
    def test_unverified_payment_cannot_download_zip(self, _mock_verify):
        response = self.client.get(
            reverse('dashboard:download_engineeringcollege_project'),
            {'order': self.payment.merchant_order_id},
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('dashboard:project_download_payment'), response['Location'])
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.download_count, 0)

    @patch('dashboard.views._iter_engineeringcollege_source_files', return_value=[])
    @patch('dashboard.views._phonepe_verify_payment', return_value=True)
    def test_verified_payment_downloads_zip_and_counts_once(self, _mock_verify, _mock_files):
        response = self.client.get(
            reverse('dashboard:download_engineeringcollege_project'),
            {'order': self.payment.merchant_order_id},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/zip')
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.download_count, 1)

    @patch('dashboard.views._phonepe_verify_payment', return_value=True)
    def test_software_engineering_zip_contains_updated_faculty_pdf_header(self, _mock_verify):
        response = self.client.get(
            reverse('dashboard:download_engineeringcollege_project'),
            {'order': self.payment.merchant_order_id},
        )

        self.assertEqual(response.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            paths = (
                'EngineeringCollege Project/Project Source/dashboard/templates/dashboard/faculty_pdf.html',
                'EngineeringCollege Project/Modules/User Interface/dashboard/templates/dashboard/faculty_pdf.html',
            )
            for path in paths:
                with self.subTest(path=path):
                    template = archive.read(path).decode('utf-8')
                    header = template.split('<!-- 1. PERSONAL INFORMATION -->', 1)[0]
                    body_header = header.split('<body>', 1)[1]

                    self.assertIn('FACULTY PROFILE REPORT', body_header)
                    self.assertIn('photo-box', body_header)
                    self.assertNotIn('ENGINEERING COLLEGE', body_header)
                    self.assertNotIn('DEPARTMENT OF INFORMATION TECHNOLOGY', body_header)
                    self.assertNotIn('Employee Code:', body_header)
                    self.assertNotIn('Generated:', body_header)

            domain_manifest = archive.read(
                'EngineeringCollege Project/Project Source/'
                'project_domains/machine-learning/projects.json'
            ).decode('utf-8')
            self.assertIn('"projects"', domain_manifest)
            self.assertIn(
                'EngineeringCollege Project/Documentation/LOCAL_RUN_GUIDE.md',
                archive.namelist(),
            )
            self.assertIn(
                'EngineeringCollege Project/Databases/SCHEMA_NOTES.md',
                archive.namelist(),
            )

    @patch('dashboard.views._phonepe_verify_payment', return_value=True)
    def test_domain_project_manifest_controls_zip_source_and_amount(self, _mock_verify):
        with tempfile.TemporaryDirectory() as temp_dir:
            domain_root = Path(temp_dir)
            project_folder = domain_root / 'machine-learning' / 'ml-demo'
            project_folder.mkdir(parents=True)
            (project_folder / 'Documentation').mkdir()
            (project_folder / 'Databases').mkdir()
            (project_folder / '.venv').mkdir()
            (project_folder / 'model.py').write_text('print("ML demo")\n', encoding='utf-8')
            (project_folder / 'Documentation' / 'README.md').write_text('Run locally\n', encoding='utf-8')
            (project_folder / 'Databases' / 'README.md').write_text('Database notes\n', encoding='utf-8')
            (project_folder / '.venv' / 'private.txt').write_text('do not package\n', encoding='utf-8')
            (domain_root / 'machine-learning' / 'projects.json').write_text(
                json.dumps({
                    'projects': [{
                        'slug': 'ml-demo',
                        'name': 'ML Demo',
                        'description': 'Isolated machine learning project.',
                        'zip': {
                            'enabled': True,
                            'amount_paise': 25000,
                            'source': 'project-folder',
                        },
                    }],
                }),
                encoding='utf-8',
            )
            payment = ProjectDownloadPayment.objects.create(
                merchant_order_id='ML-DEMO-ORDER',
                session_key=self.payment.session_key,
                domain_slug='machine-learning',
                project_slug='ml-demo',
                amount_paise=25000,
                status='COMPLETED',
            )

            with patch.object(dashboard_views, 'PROJECT_DOMAIN_ROOT', domain_root):
                detail_response = self.client.get(
                    reverse('dashboard:project_detail', args=['machine-learning', 'ml-demo'])
                )
                zip_response = self.client.get(
                    reverse('dashboard:download_project_zip', args=['machine-learning', 'ml-demo']),
                    {'order': payment.merchant_order_id},
                )

        self.assertEqual(detail_response.status_code, 410)
        self.assertEqual(zip_response.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(zip_response.content)) as archive:
            self.assertIn('ML Demo/model.py', archive.namelist())
            self.assertIn('ML Demo/Documentation/README.md', archive.namelist())
            self.assertIn('ML Demo/Databases/README.md', archive.namelist())
            self.assertNotIn('ML Demo/.venv/private.txt', archive.namelist())
            self.assertNotIn('ML Demo/dashboard/views.py', archive.namelist())

    def test_payment_url_qr_is_embedded_png(self):
        qr_data_uri = dashboard_views._payment_url_qr_data_uri(
            'https://mercury.phonepe.com/transact/checkout-test'
        )

        self.assertTrue(qr_data_uri.startswith('data:image/png;base64,'))
        self.assertGreater(len(qr_data_uri), 100)

    def test_non_phonepe_url_is_never_rendered_as_payment_qr(self):
        self.assertEqual(
            dashboard_views._payment_url_qr_data_uri('https://example.com/fake-payment'),
            '',
        )

    @patch('dashboard.views._phonepe_create_payment')
    def test_show_qr_action_creates_order_and_returns_to_payment_page(self, mock_create):
        mock_create.return_value = 'https://mercury.phonepe.com/transact/checkout-test'
        with patch.dict(os.environ, {
            'PHONEPE_CLIENT_ID': 'test-client',
            'PHONEPE_CLIENT_SECRET': 'test-secret',
        }):
            response = self.client.post(
                reverse('dashboard:initiate_project_download_payment'),
                {'checkout_mode': 'qr'},
            )

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('dashboard:project_download_payment'), response['Location'])
        self.assertIn('order=', response['Location'])

    def test_direct_start_url_get_returns_to_payment_page(self):
        response = self.client.get(reverse('dashboard:initiate_project_download_payment'))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('dashboard:project_download_payment'))

    @patch('dashboard.views.ProjectDownloadPayment.objects.create')
    def test_order_creation_database_error_returns_to_payment_page(self, mock_create):
        mock_create.side_effect = DatabaseError('missing payment table')
        with patch.dict(os.environ, {
            'PHONEPE_CLIENT_ID': 'test-client',
            'PHONEPE_CLIENT_SECRET': 'test-secret',
        }):
            response = self.client.post(reverse('dashboard:initiate_project_download_payment'))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('dashboard:project_download_payment'))

    @patch('dashboard.views._phonepe_verify_payment', return_value=False)
    def test_pending_payment_page_displays_hosted_checkout_qr(self, _mock_verify):
        self.payment.payment_url = 'https://mercury.phonepe.com/transact/checkout-test'
        self.payment.save(update_fields=['payment_url', 'updated_at'])

        response = self.client.get(
            reverse('dashboard:project_download_payment'),
            {'order': self.payment.merchant_order_id},
        )

        self.assertContains(response, 'data:image/png;base64,')
        self.assertContains(response, 'Open PhonePe Checkout')


@override_settings(SECURE_SSL_REDIRECT=False)
class EvaluationWorkbookExportTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username='evaluation-export-admin', password='test-password')
        self.client.force_login(self.user)

    def _row_for_sheet(self, sheet_number):
        if sheet_number in {'1', '2'}:
            return {
                'rollNo': '24C11A1201',
                'attendance': '95',
                'mid1Obj': '8',
                'mid1Desc': '18',
                'mid2Obj': '7',
                'mid2Desc': '17',
                'assignment': '5',
                'viva': '5',
            }
        return {
            'rollNo': '24C11A1201',
            'attendance': '95',
            'mid1Cia': '9',
            'mid1Viva': '9',
            'mid1Exam': '9',
            'mid2Cia': '9',
            'mid2Viva': '9',
            'mid2Exam': '9',
            'project': '9',
        }

    def test_workbooks_include_calculated_table_columns_for_all_evaluations(self):
        for sheet_number in '1234':
            with self.subTest(sheet_number=sheet_number):
                workbook_stream = create_evaluation_workbook(
                    sheet_number,
                    'Test Subject',
                    [self._row_for_sheet(sheet_number)],
                )
                workbook = load_workbook(workbook_stream, data_only=False)
                worksheet = workbook[f'Evaluation {sheet_number}']
                workbook_stream.seek(0)
                calculated_workbook = load_workbook(workbook_stream, data_only=True)
                calculated_sheet = calculated_workbook[f'Evaluation {sheet_number}']
                table = next(iter(worksheet.tables.values()))
                calculated_columns = {
                    column.name: column.calculatedColumnFormula
                    for column in table.tableColumns
                }

                self.assertIn('Grade', calculated_columns)
                self.assertIn('Attendance Rank', calculated_columns)
                self.assertIn('Allocated Attendance Grade', calculated_columns)
                self.assertTrue(all(value is None for value in calculated_columns.values()))
                self.assertEqual(worksheet['A5'].value, '24C11A1201')
                self.assertTrue(workbook['Summary']['C6'].value.startswith('=COUNTIF('))
                self.assertTrue(workbook.calculation.fullCalcOnLoad)
                formula_cells = [
                    cell for row in worksheet.iter_rows(min_row=5, max_row=5) for cell in row
                    if cell.data_type == 'f'
                ]
                self.assertTrue(formula_cells)
                self.assertTrue(all(calculated_sheet[cell.coordinate].value is not None for cell in formula_cells))
                self.assertTrue(all(
                    f'Evaluation{sheet_number}Marks[' not in cell.value
                    for cell in formula_cells
                ))
                if sheet_number in {'3', '4'}:
                    self.assertEqual(calculated_sheet['G5'].value, 27)
                    self.assertEqual(calculated_sheet['K5'].value, 27)
                    self.assertEqual(calculated_sheet['L5'].value, 27)
                    self.assertEqual(calculated_sheet['N5'].value, 36)
                    self.assertEqual(calculated_sheet['O5'].value, 'A+')
                    if sheet_number == '3':
                        self.assertEqual(worksheet['G5'].value, '=IF(COUNTA(D5,E5,F5)=0,"",SUM(D5,E5,F5))')
                        self.assertEqual(worksheet['K5'].value, '=IF(COUNTA(H5,I5,J5)=0,"",SUM(H5,I5,J5))')
                        self.assertEqual(
                            worksheet['L5'].value,
                            '=IF(COUNTA(D5,E5,F5,H5,I5,J5)=0,"",ROUND((N(G5)+N(K5))/2,0))',
                        )
                        self.assertEqual(
                            worksheet['N5'].value,
                            '=IF(COUNTA(D5,E5,F5,H5,I5,J5,M5)=0,"",MIN(N(L5)+N(M5),40))',
                        )
                        self.assertEqual(table.ref, 'A4:S1004')
                        self.assertTrue(worksheet['N1004'].value.startswith('=IF('))
                    else:
                        self.assertEqual(worksheet['G5'].value, '=SUM(D5,E5,F5)')
                        self.assertEqual(worksheet['K5'].value, '=SUM(H5,I5,J5)')
                        self.assertEqual(worksheet['L5'].value, '=ROUND((G5+K5)/2,0)')
                        self.assertEqual(worksheet['N5'].value, '=MIN(L5+N(M5),40)')

    def test_download_endpoint_returns_xlsx_for_selected_evaluation(self):
        response = self.client.post(
            reverse('dashboard:exam_branch_download_evaluation'),
            data=json.dumps({
                'sheetNumber': '3',
                'subjectName': 'Data Mining Lab',
                'students': [self._row_for_sheet('3')],
            }),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        self.assertIn('internal_evaluation_3.xlsx', response['Content-Disposition'])
        workbook = load_workbook(io.BytesIO(response.content), data_only=False)
        self.assertEqual(workbook['Evaluation 3']['A5'].value, '24C11A1201')

    def test_download_endpoint_rejects_invalid_marks(self):
        row = self._row_for_sheet('1')
        row['mid1Obj'] = '15'
        response = self.client.post(
            reverse('dashboard:exam_branch_download_evaluation'),
            data=json.dumps({
                'sheetNumber': '1',
                'subjectName': 'Test Subject',
                'students': [row],
            }),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('mid1Obj', response.json()['error'])


@override_settings(ROOT_URLCONF='engineeringcollege.urls', SECURE_SSL_REDIRECT=False)
class ExamBranchR25ECESyllabusTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username='ece-syllabus-admin', password='test-password')
        self.client.force_login(self.user)
        dashboard_views.get_syllabus_page_subjects_by_regulation.cache_clear()

    def test_r25_ece_syllabus_subjects_match_course_structure(self):
        expected_by_sem = {
            ('1', '1'): [
                ('2599101', 'Matrices and Calculus'),
                ('2599106', 'Engineering Physics'),
                ('2505103', 'C Programming & Data Structures'),
                ('2503101', 'Computer Aided Engineering Graphics'),
                ('2502103', 'Basic Electrical Engineering'),
                ('2599107', 'Engineering Physics Lab'),
                ('2505104', 'C Programming & Data Structures Lab'),
                ('2502104', 'Basic Electrical Engineering Laboratory'),
                ('2505105', 'IT Workshop'),
                ('', 'Induction Program'),
            ],
            ('1', '2'): [
                ('2599201', 'Ordinary Differential Equations and Vector Calculus'),
                ('2599204', 'Engineering Chemistry'),
                ('2599205', 'English for Skill Enhancement'),
                ('2504201', 'Electronic Devices and Circuits'),
                ('2504202', 'Network Analysis and Synthesis'),
                ('2599206', 'Engineering Chemistry Lab'),
                ('2503202', 'Engineering Workshop'),
                ('2599207', 'English Language and Communication Skills Lab'),
                ('2504203', 'Electronic Devices and Circuits Lab'),
            ],
            ('2', '1'): [
                ('2504303', 'Probability Theory and Stochastic Processes'),
                ('2504304', 'Signals and Systems'),
                ('2504305', 'Digital Logic Design'),
                ('2504306', 'Electronic Circuit Analysis'),
                ('2505301', 'Python Programming'),
                ('2504307', 'Modelling and Simulation Lab'),
                ('2504308', 'Digital Logic Design Lab'),
                ('2504309', 'Electronic Circuit Analysis Laboratory'),
                ('2505302', 'Python Programming Lab'),
                ('2505303', 'Skill Development Course-1 Linux and Shell Scripting'),
                ('2599304', 'Environmental Science / Indian Knowledge System'),
            ],
            ('2', '2'): [
                ('2599402', 'Numerical Methods and Complex Variables'),
                ('2504403', 'Electromagnetic Fields and Transmission Lines'),
                ('2504404', 'Analog and Digital Communications'),
                ('2504405', 'Linear and Digital IC Applications'),
                ('2504406', 'Control Systems'),
                ('2588401', 'Innovation and Entrepreneurship'),
                ('2599403', 'Computational Mathematics Lab'),
                ('2504407', 'Analog and Digital Communications Laboratory'),
                ('2504408', 'Linear and Digital IC Applications Laboratory'),
                ('2504409', 'Skill Development Course - 2 Web and Mobile Applications'),
            ],
        }

        url = reverse('dashboard:exam_branch_syllabus_subjects')
        for (year, semester), expected_subjects in expected_by_sem.items():
            response = self.client.get(url, {
                'regulation': 'R25',
                'branch': 'ECE',
                'year': year,
                'semester': semester,
            })
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload['regulation'], 'R25')
            self.assertEqual(payload['branch'], 'ECE')
            self.assertIn('ECE', payload['branches'])
            actual = [(s['code'], s['name']) for s in payload['subjects']]
            self.assertEqual(actual, expected_subjects)

    def test_r25_eee_syllabus_subjects_match_course_structure(self):
        expected_by_sem = {
            ('1', '1'): [
                ('2599101', 'Matrices and Calculus'),
                ('2599106', 'Engineering Physics'),
                ('2505103', 'C Programming & Data Structures'),
                ('2503101', 'Computer Aided Engineering Graphics'),
                ('2502101', 'Electrical Circuits - I'),
                ('2599107', 'Engineering Physics Laboratory'),
                ('2505104', 'C Programming & Data Structures Laboratory'),
                ('2502102', 'Electrical Circuits - I Laboratory'),
                ('2505105', 'IT Workshop'),
                ('', 'Induction Program'),
            ],
            ('1', '2'): [
                ('2599201', 'Ordinary Differential Equations and Vector Calculus'),
                ('2599204', 'Engineering Chemistry'),
                ('2599205', 'English for Skill Enhancement'),
                ('2505201', 'Python Programming'),
                ('2502203', 'Electrical Circuits - II'),
                ('2599206', 'Engineering Chemistry Laboratory'),
                ('2505202', 'Python Programming Laboratory'),
                ('2502204', 'Electrical Circuits - II Laboratory'),
                ('2599207', 'English Language and Communication Skills Laboratory'),
                ('2503202', 'Engineering Workshop'),
            ],
            ('2', '1'): [
                ('2502301', 'Electromagnetic Fields'),
                ('2502302', 'Electrical Machines - I'),
                ('2504301', 'Electronic Devices and Circuits'),
                ('2502303', 'Power Systems - I'),
                ('2502304', 'Electrical Measurements and Sensors'),
                ('2588301', 'Innovation and Entrepreneurship'),
                ('2502305', 'Electrical Machines - I Laboratory'),
                ('2502306', 'Electrical Measurements and Sensors Laboratory'),
                ('2504302', 'Electronic Devices and Circuits Laboratory'),
                ('2502307', 'Design of Electrical Systems using AutoCAD'),
                ('2599304', 'Environmental Science /IKS'),
            ],
            ('2', '2'): [
                ('2599402', 'Numerical Methods and Complex Variables'),
                ('2502401', 'Electrical Machines - II'),
                ('2502402', 'Power Systems - II'),
                ('2504401', 'Digital Electronics'),
                ('2502403', 'Control Systems'),
                ('2599403', 'Computational Mathematics Laboratory (Using Python/MATLAB Software)'),
                ('2502404', 'Electrical Machines - II Laboratory'),
                ('2502405', 'Control Systems Laboratory'),
                ('2504402', 'Digital Electronics Laboratory'),
                ('2502406', 'PCB Design'),
                ('2599404', 'Gender Sensitization Lab/ Human Values and Professional Ethics'),
            ],
        }

        url = reverse('dashboard:exam_branch_syllabus_subjects')
        for (year, semester), expected_subjects in expected_by_sem.items():
            response = self.client.get(url, {
                'regulation': 'R25',
                'branch': 'EEE',
                'year': year,
                'semester': semester,
            })
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload['regulation'], 'R25')
            self.assertEqual(payload['branch'], 'EEE')
            self.assertIn('EEE', payload['branches'])
            actual = [(s['code'], s['name']) for s in payload['subjects']]
            self.assertEqual(actual, expected_subjects)
