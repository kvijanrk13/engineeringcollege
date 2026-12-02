import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const template = fs.readFileSync(new URL('../dashboard/templates/dashboard/exambranch.html', import.meta.url), 'utf8');
const scripts = [...template.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)]
  .filter(([, attributes]) => !/\bsrc\s*=|application\/json/i.test(attributes))
  .map(([, , code]) => code.replace(/\{%[\s\S]*?%\}/g, '/test-url/').replace(/\{\{[\s\S]*?\}\}/g, 'test-value'));
const script = scripts.find(source => source.includes('function generateBalancedClassTimeTable('));
assert.ok(script, 'Expected timetable generator script');

function extractFunction(name) {
  const start = script.indexOf(`function ${name}(`);
  assert.ok(start >= 0, `Expected ${name}`);
  const end = script.indexOf('\n        function ', start + 1);
  return script.slice(start, end < 0 ? undefined : end);
}

const builderStubs = `
function normalizeSubjectNameForSchedule(value) { return String(value || '').trim().toUpperCase(); }
function normalizeSubjectSelections(value) { return value || []; }
function shouldExcludeFromMainClassTimeTable() { return false; }
function getShortSubjectLabel(value) { return /project\\s*stage/i.test(value) ? 'Project Stage-II' : String(value).trim(); }
function getFacultyScheduleKey(selection) { return selection.facultyKey || ''; }
function getStandardLabRoomNumber() { return ''; }
function isLaboratorySubject() { return false; }
function isR25TwoOneITContext() { return false; }
function isR25TwoOneAIMLContext() { return false; }
function isR25TwoTwoITContext() { return false; }
function isR25TwoTwoAIMLContext() { return false; }
function isR22ThreeTwoAIMLContext() { return false; }
function isR22ThreeTwoITContext() { return false; }
function isR22FourTwoContext(context) { return context.year === '4' && context.semester === '2' && context.regulation === 'R22'; }
function isProjectStageTwoSubject(value) { return /\\bproject\\s*stage\\s*[-–]?\\s*(?:ii|2)\\b/i.test(value || ''); }
`;
const builderContext = vm.createContext({});
vm.runInContext(
  builderStubs + extractFunction('buildClassAssignments') + '\nglobalThis.build = buildClassAssignments;',
  builderContext
);

const expectedTargets = {
  'Algorithms': 4,
  'Operating Systems': 4,
  'Computer Networks': 4,
  'Project Stage-II including Seminar (6 days)': 18,
  'Seminar': 3,
  'Mentoring': 1,
  'Library': 1,
  'Sports': 1
};
const periodOrder = ['P1', 'P2', 'P3', 'P4', 'P5', 'P6'];
const days = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];

const generatorStubs = `
const periodOrder = ${JSON.stringify(periodOrder)};
function normalizeClassValue(value) { return String(value || '').trim().toUpperCase(); }
function normalizeAcademicLevelValue(value) { return String(value || ''); }
function normalizeSubjectNameForSchedule(value) { return String(value || '').trim().toUpperCase(); }
function isProjectStageTwoSubject(value) { return /\\bproject\\s*stage\\s*[-–]?\\s*(?:ii|2)\\b/i.test(value || ''); }
function isR22FourTwoContext(context) { return context.year === '4' && context.semester === '2' && context.regulation === 'R22'; }
function isR25TwoTwoITContext(context) { return context.regulation === 'R25' && context.year === '2' && context.semester === '2' && context.branch === 'IT'; }
function isR25TwoTwoAIMLContext(context) { return context.regulation === 'R25' && context.year === '2' && context.semester === '2' && context.branch === 'AIML'; }
function isR22ThreeTwoITContext(context) { return context.regulation === 'R22' && context.year === '3' && context.semester === '2' && context.branch === 'IT'; }
function isR22ThreeTwoAIMLContext(context) { return context.regulation === 'R22' && context.year === '3' && context.semester === '2' && context.branch === 'AIML'; }
function shuffleTimetableValues(values) { return values.slice(); }
let activeSlots = [];
function setActiveSlots(slots) { activeSlots = slots; }
function getClassSlot(day, period, slots) { return slots.find(slot => slot.dataset.day === day && slot.dataset.period === period) || null; }
function getTimeTableSlotCell(slot) { return slot.cell; }
function getSlotPeriodIndex(slot) { return periodOrder.indexOf(slot.dataset.period); }
function getAssignmentSlotDisplayName(assignment) { return assignment.displayName || assignment.subjectName; }
function mergeSlotWithNextPeriod(slot, label) {
  const index = periodOrder.indexOf(slot.dataset.period);
  const next = getClassSlot(slot.dataset.day, periodOrder[index + 1], activeSlots);
  if (!next) return false;
  slot.value = label;
  next.cell.style.display = 'none';
  return true;
}
function hasLabRoomPeriodConflict() { return false; }
function getFacultyDayOccupancy(map, faculty, day) {
  if (!map.has(faculty)) map.set(faculty, new Map());
  const facultyDays = map.get(faculty);
  if (!facultyDays.has(day)) facultyDays.set(day, new Set());
  return facultyDays.get(day);
}
function hasFacultyConflict(map, faculty, day, start, duration) {
  if (!faculty) return false;
  const facultyDays = map.get(faculty);
  const used = facultyDays && facultyDays.get(day);
  for (let offset = 0; offset < duration; offset += 1) {
    if (used && used.has(start + offset)) return true;
  }
  return false;
}
function reserveFacultyPeriods(map, faculty, day, start, duration) {
  if (!faculty) return;
  const used = getFacultyDayOccupancy(map, faculty, day);
  for (let offset = 0; offset < duration; offset += 1) used.add(start + offset);
}
function requiresMorningTheoryCoverage(context) { return context.year === '4' && context.semester === '2'; }
`;
const generatorContext = vm.createContext({ console, Math });
vm.runInContext(
  generatorStubs + extractFunction('generateBalancedClassTimeTable') +
  '\nglobalThis.generate = generateBalancedClassTimeTable;',
  generatorContext
);

for (const branch of ['IT', 'AIML']) {
  const selections = Object.keys(expectedTargets).map((subjectName, index) => ({
    subjectName,
    facultyKey: subjectName === 'Seminar' ? 'faculty-0' : `faculty-${index}`
  }));
  const context = { regulation: 'R22', year: '4', semester: '2', branch };
  const assignments = builderContext.build(selections, context);
  assert.equal(assignments.length, 8);
  assert.equal(assignments.reduce((total, assignment) => total + assignment.targetHours, 0), 36);
  for (const assignment of assignments) {
    assert.equal(assignment.targetHours, expectedTargets[assignment.subjectName]);
  }

  const slots = days.flatMap(day => periodOrder.map(period => ({
    value: '',
    dataset: { day, period },
    cell: { style: { display: 'table-cell' }, colSpan: 1 }
  })));
  const occupancy = new Map();
  const result = generatorContext.generate({ ...context, slots }, assignments, occupancy, null);
  assert.equal(result.totalHours, 36);
  for (const assignment of assignments) {
    assert.equal(result.counts[assignment.subjectName], assignment.targetHours);
    const occurrences = slots.filter(slot => slot.value === assignment.displayName);
    assert.equal(occurrences.length, assignment.targetHours, assignment.subjectName);
    if (!assignment.subjectName.includes('Project Stage-II')) {
      assert.equal(new Set(occurrences.map(slot => slot.dataset.day)).size, assignment.targetHours, assignment.subjectName);
      if (assignment.targetHours === 4) {
        assert.ok(new Set(occurrences.map(slot => slot.dataset.period)).size >= 2, assignment.subjectName);
      }
    }
  }
  for (const day of days) {
    const projectPeriods = slots
      .filter(slot => slot.dataset.day === day && slot.value === 'Project Stage-II')
      .map(slot => periodOrder.indexOf(slot.dataset.period))
      .sort();
    assert.deepEqual(projectPeriods, [3, 4, 5]);
  }
  for (const day of days) {
    for (const periodIndex of periodOrder.map((_, index) => index)) {
      const reservedFaculty = [...occupancy.entries()].filter(([, facultyDays]) =>
        facultyDays.get(day)?.has(periodIndex));
      assert.ok(reservedFaculty.length <= 1, `Faculty clash on ${branch} ${day}/${periodIndex}`);
    }
  }

  const blockedSlots = days.flatMap(day => periodOrder.map(period => ({
    value: '',
    dataset: { day, period },
    cell: { style: { display: 'table-cell' }, colSpan: 1 }
  })));
  const blockedOccupancy = new Map();
  generatorContext.getFacultyDayOccupancy(blockedOccupancy, 'faculty-3', 'MON').add(3);
  const blockedResult = generatorContext.generate({ ...context, slots: blockedSlots }, assignments, blockedOccupancy, null);
  assert.equal(blockedResult.totalHours, 0);
  assert.ok(blockedSlots.every(slot => slot.value === ''), 'Do not partially schedule a conflicted project block');
}

for (const branch of ['IT', 'AIML']) {
  const legacyLoads = [
    {
      context: { regulation: 'R25', year: '2', semester: '2', branch },
      assignments: [
        ...Array.from({ length: 6 }, (_, index) => ({ subjectName: `II-II Theory ${index + 1}`, targetHours: 4, isLab: false, isActivity: false })),
        ...Array.from({ length: 5 }, (_, index) => ({ subjectName: `II-II Lab ${index + 1}`, targetHours: 2, isLab: true, isActivity: false })),
        { subjectName: 'Sports', targetHours: 1, isLab: false, isActivity: true },
        { subjectName: 'Library', targetHours: 1, isLab: false, isActivity: true }
      ]
    },
    {
      context: { regulation: 'R22', year: '3', semester: '2', branch },
      assignments: [
        ...Array.from({ length: 5 }, (_, index) => ({ subjectName: `III-II Theory ${index + 1}`, targetHours: 5, isLab: false, isActivity: false })),
        ...Array.from({ length: 4 }, (_, index) => ({ subjectName: `III-II Lab ${index + 1}`, targetHours: 2, isLab: true, isActivity: false })),
        { subjectName: 'Sports', targetHours: 1, isLab: false, isActivity: true },
        { subjectName: 'Library', targetHours: 1, isLab: false, isActivity: true },
        { subjectName: 'Seminar', targetHours: 1, isLab: false, isActivity: true }
      ]
    }
  ];

  for (const { context, assignments } of legacyLoads) {
    const slots = days.flatMap(day => periodOrder.map(period => ({
      value: '',
      dataset: { day, period },
      cell: { style: { display: 'table-cell' }, colSpan: 1 }
    })));
    generatorContext.setActiveSlots(slots);
    const occupancy = new Map();
    const result = generatorContext.generate({ ...context, slots }, assignments, occupancy, null);
    assert.equal(result.totalHours, 36, `${context.year}-${context.semester} ${branch}: ${JSON.stringify(result.counts)}`);
    for (const assignment of assignments) {
      assert.equal(result.counts[assignment.subjectName], assignment.targetHours, `${assignment.subjectName}: ${JSON.stringify(result.counts)}`);
    }
    for (const assignment of assignments.filter(item => !item.isLab && !item.isActivity)) {
      const occurrences = slots.filter(slot => slot.value === assignment.subjectName);
      assert.equal(new Set(occurrences.map(slot => slot.dataset.day)).size, assignment.targetHours);
      assert.ok(new Set(occurrences.map(slot => slot.dataset.period)).size >= 2, assignment.subjectName);
    }
    for (const day of days) {
      for (let periodIndex = 0; periodIndex < periodOrder.length; periodIndex += 1) {
        const reservedFaculty = [...occupancy.entries()].filter(([, facultyDays]) =>
          facultyDays.get(day)?.has(periodIndex));
        assert.ok(reservedFaculty.length <= 1, `Faculty clash on ${context.year}-${context.semester} ${branch} ${day}/${periodIndex}`);
      }
    }
  }
}

console.log('IV-II, II-II, and III-II IT/AIML schedules passed load and clash checks.');
