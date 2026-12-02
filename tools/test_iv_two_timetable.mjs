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

const subjectLabelContext = vm.createContext({});
vm.runInContext(`
function normalizeClassValue(value) { return String(value || '').trim().toUpperCase(); }
function normalizeSubjectNameForSchedule(value) { return String(value || '').trim().toUpperCase(); }
function isProjectStageTwoSubject(value) { return /\\bproject\\s*stage\\s*[-–]?\\s*(?:ii|2)\\b/i.test(value || ''); }
function uniqueSubjectNames(values) { return [...new Set(values.filter(Boolean))]; }
function buildSubjectAcronym() { return 'ACRONYM'; }
` +
  extractFunction('isLaboratorySubject') +
  extractFunction('getScheduleLabelsForSubjectName') +
  extractFunction('getShortSubjectLabel') +
  extractFunction('getCanonicalSubjectSelectionName') +
  extractFunction('getSubjectShortDisplayName') +
  extractFunction('getSubjectDisplayLabel') +
  extractFunction('getFacultySubjectSelectionLabel') +
  '\nglobalThis.isLab = isLaboratorySubject; globalThis.labels = getScheduleLabelsForSubjectName; globalThis.shortLabel = getShortSubjectLabel; globalThis.displayName = getSubjectShortDisplayName; globalThis.displayLabel = getSubjectDisplayLabel; globalThis.facultySelectionLabel = getFacultySubjectSelectionLabel;',
  subjectLabelContext
);
const internshipSubject = 'INDUSTRIAL ORIENTED MINI PROJECT/ INTERNSHIP/ SKILL DEVELOPMENT COURSE';
const legacyInternshipSubject = `${internshipSubject} (BIG DATASPARK)`;
assert.equal(subjectLabelContext.displayName('CS606PW', legacyInternshipSubject), internshipSubject);
assert.equal(subjectLabelContext.displayLabel('CS606PW', legacyInternshipSubject), `CS606PW - ${internshipSubject}`);
assert.equal(subjectLabelContext.facultySelectionLabel('CS606PW', legacyInternshipSubject), `CS606PW - ${internshipSubject}`);
assert.equal(subjectLabelContext.facultySelectionLabel('CS501PC', 'DESIGN AND ANALYSIS OF ALGORITHMS'), 'CS501PC - DESIGN AND ANALYSIS OF ALGORITHMS');
assert.equal(subjectLabelContext.facultySelectionLabel('', 'INTERNSHIP'), 'INTERNSHIP');
assert.equal(subjectLabelContext.shortLabel(internshipSubject), 'INTERNSHIP');
assert.equal(subjectLabelContext.shortLabel(legacyInternshipSubject), 'INTERNSHIP');
assert.equal(subjectLabelContext.isLab(internshipSubject), true);
assert.ok(subjectLabelContext.labels(legacyInternshipSubject).includes('INTERNSHIP'));
assert.ok(!subjectLabelContext.labels(legacyInternshipSubject).includes('Flutter Lab'));
const flutterSdcSubject = 'SKILL DEVELOPMENT COURSE (UI DESIGN FLUTTER)';
assert.equal(subjectLabelContext.shortLabel(flutterSdcSubject), 'Flutter Lab');
assert.equal(subjectLabelContext.isLab(flutterSdcSubject), true);

const builderStubs = `
function normalizeSubjectNameForSchedule(value) { return String(value || '').trim().toUpperCase(); }
function normalizeSubjectSelections(value) { return value || []; }
function shouldExcludeFromMainClassTimeTable() { return false; }
function getShortSubjectLabel(value) {
  if (/industrial oriented mini project.*internship.*skill development course/i.test(value)) return 'INTERNSHIP';
  return /project\\s*stage/i.test(value) ? 'Project Stage-II' : String(value).trim();
}
function getFacultyScheduleKey(selection) { return selection.facultyKey || ''; }
function getStandardLabRoomNumber() { return ''; }
function isLaboratorySubject(value) { return /LAB(?:ORATORY)?/i.test(value || ''); }
function isR25TwoOneITContext() { return false; }
function isR25TwoOneAIMLContext() { return false; }
function isR25TwoTwoITContext() { return false; }
function isR25TwoTwoAIMLContext() { return false; }
function isR22ThreeTwoAIMLContext() { return false; }
function isR22ThreeTwoITContext(context) { return context.regulation === 'R22' && context.year === '3' && context.semester === '2' && context.branch === 'IT'; }
function isR22FourTwoContext(context) { return context.year === '4' && context.semester === '2' && context.regulation === 'R22'; }
function isProjectStageTwoSubject(value) { return /\\bproject\\s*stage\\s*[-–]?\\s*(?:ii|2)\\b/i.test(value || ''); }
`;
const builderContext = vm.createContext({});
vm.runInContext(
  builderStubs +
  extractFunction('isR22ThreeTwoITInternship') +
  extractFunction('isR22ThreeTwoITSeminarOrMentoring') +
  extractFunction('buildClassAssignments') +
  '\nglobalThis.build = buildClassAssignments; globalThis.isITInternship = isR22ThreeTwoITInternship; globalThis.isSeminarOrMentoring = isR22ThreeTwoITSeminarOrMentoring;',
  builderContext
);

for (const branch of ['IT', 'AIML']) {
  const internshipAssignments = builderContext.build([{
    subjectCode: 'CS606PW',
    subjectName: internshipSubject,
    facultyKey: 'internship-faculty'
  }], { regulation: 'R22', year: '3', semester: '2', branch });
  const internshipAssignment = internshipAssignments.find(assignment => assignment.displayName === 'INTERNSHIP');
  assert.ok(internshipAssignment);
  assert.equal(internshipAssignment.targetHours, 2);
  assert.equal(internshipAssignment.isLab, true);
  assert.equal(internshipAssignments.length, branch === 'IT' ? 4 : 1);
}
const itThreeTwoContext = { regulation: 'R22', year: '3', semester: '2', branch: 'IT' };
assert.equal(builderContext.isITInternship(itThreeTwoContext, 'CS606PW', internshipSubject), true);
assert.equal(builderContext.isITInternship(itThreeTwoContext, '', 'INTERNSHIP'), true);
assert.equal(builderContext.isITInternship(
  { regulation: 'R22', year: '3', semester: '1', branch: 'IT' },
  'CS606PW',
  internshipSubject
), false);
const mentoringAssignments = builderContext.build([
  { subjectName: 'SPORTS' },
  { subjectName: 'LIBRARY' },
  { subjectName: 'MENTORING' },
  { subjectName: 'SEMINAR' }
], itThreeTwoContext);
assert.equal(mentoringAssignments.filter(builderContext.isSeminarOrMentoring).length, 1);
assert.equal(
  mentoringAssignments.find(builderContext.isSeminarOrMentoring).displayName,
  'MENTORING'
);

const r22ThreeTwoITSelections = [
  ...Array.from({ length: 5 }, (_, index) => ({ subjectName: `Theory Subject ${index + 1}` })),
  { subjectName: 'Machine Learning Laboratory' },
  { subjectName: 'Software Networks Laboratory' },
  { subjectName: 'AECS Laboratory' },
  { subjectCode: 'CS606PW', subjectName: internshipSubject }
];
const r22ThreeTwoITAssignments = builderContext.build(r22ThreeTwoITSelections, itThreeTwoContext);
assert.equal(r22ThreeTwoITAssignments.filter(assignment => !assignment.isLab && !assignment.isActivity).length, 5);
assert.ok(r22ThreeTwoITAssignments
  .filter(assignment => !assignment.isLab && !assignment.isActivity)
  .every(assignment => assignment.targetHours === 5));
assert.equal(r22ThreeTwoITAssignments.filter(assignment => assignment.isLab).length, 4);
assert.equal(r22ThreeTwoITAssignments.filter(assignment => assignment.isActivity).length, 3);
assert.deepEqual(
  [...r22ThreeTwoITAssignments]
    .filter(assignment => assignment.isActivity)
    .map(assignment => assignment.displayName)
    .sort(),
  ['LIBRARY', 'SEMINAR', 'SPORTS']
);
assert.equal(r22ThreeTwoITAssignments.reduce((total, assignment) => total + assignment.targetHours, 0), 36);

const storageContext = vm.createContext({
  previousTimeTableStorageKeys: [
    'examBranchTimeTableDataR22ThreeTwoITSeminarV25',
    'examBranchTimeTableDataR22ThreeTwoITInternshipV24',
    'examBranchTimeTableDataR22DataMiningLabV23'
  ],
  timeTableStorageKey: 'examBranchTimeTableDataR22ThreeTwoITFixedActivitiesV26',
  localStorage: new Map([
    ['examBranchTimeTableDataR22DataMiningLabV23', 'main timetable'],
    ['examBranchTimeTableDataR22DataMiningLabV23.person.1', 'person one timetable'],
    ['examBranchTimeTableDataR22DataMiningLabV23.person.2', 'person two timetable'],
    ['examBranchTimeTableDataR22ThreeTwoITInternshipV24', 'newer main timetable'],
    ['examBranchTimeTableDataR22ThreeTwoITInternshipV24.person.1', 'newer person one timetable'],
    ['examBranchTimeTableDataR22ThreeTwoITSeminarV25', 'newest main timetable']
  ])
});
vm.runInContext(`
const storage = localStorage;
globalThis.storedValues = storage;
globalThis.localStorage = {
  getItem(key) { return storage.has(key) ? storage.get(key) : null; },
  setItem(key, value) { storage.set(key, String(value)); },
  removeItem(key) { storage.delete(key); }
};
function getTimeTableStorageKey(person) {
  return person === '1' || person === '2'
    ? timeTableStorageKey + '.person.' + person
    : timeTableStorageKey;
}
` + extractFunction('migratePreviousTimeTableData') + '\nmigratePreviousTimeTableData();',
  storageContext
);
assert.equal(storageContext.storedValues.get('examBranchTimeTableDataR22ThreeTwoITFixedActivitiesV26'), 'newest main timetable');
assert.equal(storageContext.storedValues.get('examBranchTimeTableDataR22ThreeTwoITFixedActivitiesV26.person.1'), 'newer person one timetable');
assert.equal(storageContext.storedValues.get('examBranchTimeTableDataR22ThreeTwoITFixedActivitiesV26.person.2'), 'person two timetable');
assert.equal(storageContext.storedValues.has('examBranchTimeTableDataR22DataMiningLabV23'), false);
assert.equal(storageContext.storedValues.has('examBranchTimeTableDataR22DataMiningLabV23.person.1'), false);
assert.equal(storageContext.storedValues.has('examBranchTimeTableDataR22DataMiningLabV23.person.2'), false);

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
const periodOrder = ['9:30-10:30', '10:30-11:30', '11:40-12:40', '1:20-2:15', '2:15-3:10', '3:15-4:10'];
const days = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];
const createClassList = () => ({ add() {}, remove() {}, contains() { return false; } });
const makeScheduleSlot = (day, period) => ({
  value: '',
  dataset: { day, period },
  classList: createClassList(),
  cell: {
    style: { display: 'table-cell' },
    colSpan: 1,
    classList: createClassList()
  }
});

const fourthYearContext = vm.createContext({});
vm.runInContext(`
function normalizeClassValue(value) { return String(value || '').trim().toUpperCase(); }
function normalizeAcademicLevelValue(value) { return String(value || ''); }
` + extractFunction('normalizeBranchValue') +
  extractFunction('isR22FourTwoITContext') +
  extractFunction('isR22FourTwoAIMLContext') +
  extractFunction('isR22FourTwoContext') +
  '\nglobalThis.isRequiredContext = isR22FourTwoContext;',
  fourthYearContext
);
assert.equal(fourthYearContext.isRequiredContext({
  regulation: 'R22', year: '4', semester: '2', branch: 'IT'
}), true);
assert.equal(fourthYearContext.isRequiredContext({
  regulation: 'R22', year: '4', semester: '2', branch: 'CSE(AI&ML)'
}), true);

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
function getLabRoomDayOccupancy(map, room, day) {
  const key = String(room || '').toUpperCase();
  if (!map.has(key)) map.set(key, new Map());
  const days = map.get(key);
  if (!days.has(day)) days.set(day, new Set());
  return days.get(day);
}
function hasLabRoomPeriodConflict(map, assignment, day, start, duration) {
  if (!map || !assignment.isLab) return false;
  const used = getLabRoomDayOccupancy(map, assignment.labRoomNumber || 'UNASSIGNED', day);
  for (let offset = 0; offset < duration; offset += 1) if (used.has(start + offset)) return true;
  return false;
}
function reserveLabRoomPeriods(map, assignment, day, start, duration) {
  if (!map || !assignment.isLab) return;
  const used = getLabRoomDayOccupancy(map, assignment.labRoomNumber || 'UNASSIGNED', day);
  for (let offset = 0; offset < duration; offset += 1) used.add(start + offset);
}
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
  generatorStubs + extractFunction('isR22ThreeTwoITSeminarOrMentoring') +
  extractFunction('generateBalancedClassTimeTable') +
  '\nglobalThis.generate = generateBalancedClassTimeTable;',
  generatorContext
);

const projectMergeContext = vm.createContext({});
vm.runInContext(`
const periodOrder = ${JSON.stringify(periodOrder)};
function isProjectStageTwoSubject(value) {
  return /\\bproject\\s*stage\\s*[-–]?\\s*(?:ii|2)\\b/i.test(value || '');
}
function getClassSlot(day, period, slots) {
  return slots.find(slot => slot.dataset.day === day && slot.dataset.period === period) || null;
}
function getTimeTableSlotCell(slot) { return slot ? slot.cell : null; }
` + extractFunction('restoreProjectStageTwoMergesFromValues') +
  '\nglobalThis.restore = restoreProjectStageTwoMergesFromValues;',
  projectMergeContext
);
for (const legacyDuplicateValues of [false, true]) {
  const savedProjectSlots = days.flatMap(day => periodOrder.map(period => {
    const slot = makeScheduleSlot(day, period);
    if (period === '1:20-2:15' || (legacyDuplicateValues &&
        ['2:15-3:10', '3:15-4:10'].includes(period))) {
      slot.value = 'Project Stage-II';
    }
    return slot;
  }));
  projectMergeContext.restore(savedProjectSlots);
  const visibleProjectSlots = savedProjectSlots.filter(slot =>
    slot.value === 'Project Stage-II' && slot.cell.style.display !== 'none');
  assert.equal(visibleProjectSlots.length, days.length);
  assert.equal(visibleProjectSlots.reduce((total, slot) => total + slot.cell.colSpan, 0), 18);
  for (const day of days) {
    const start = visibleProjectSlots.find(slot => slot.dataset.day === day);
    assert.equal(start.dataset.period, '1:20-2:15');
    assert.equal(start.cell.colSpan, 3);
  }
}

const individualMergeContext = vm.createContext({});
vm.runInContext(`
function normalizeSubjectNameForSchedule(value) { return String(value || '').trim().toUpperCase(); }
function isProjectStageTwoSubject(value) {
  return /\\bproject\\s*stage\\s*[-–]?\\s*(?:ii|2)\\b/i.test(value || '');
}
function getIndividualTimeTableSlots(card) { return card.slots; }
` + extractFunction('mergeIndividualSlotWithNextPeriod') +
  extractFunction('restoreIndividualLabMergesFromValues') +
  '\nglobalThis.restore = restoreIndividualLabMergesFromValues;',
  individualMergeContext
);
const individualProjectRow = { children: [] };
const individualProjectSlots = ['1:20-2:15', '2:15-3:10', '3:15-4:10'].map((period, index) => {
  const slot = {
    value: index === 0 ? 'IV-II IT - Project Stage-II' : '',
    dataset: { day: 'MON', period },
    classList: createClassList()
  };
  const cell = {
    style: { display: '' },
    colSpan: 1,
    classList: createClassList(),
    closest() { return individualProjectRow; },
    querySelector() { return slot; }
  };
  slot.closest = () => cell;
  individualProjectRow.children.push(cell);
  return slot;
});
individualMergeContext.restore({ slots: individualProjectSlots });
assert.equal(individualProjectSlots[0].closest('td').colSpan, 3);
assert.deepEqual(individualProjectSlots.slice(1).map(slot => slot.value), ['', '']);
assert.deepEqual(individualProjectSlots.slice(1).map(slot => slot.closest('td').style.display), ['none', 'none']);

const r22ThreeTwoITSlots = days.flatMap(day => periodOrder.map(period => makeScheduleSlot(day, period)));
generatorContext.setActiveSlots(r22ThreeTwoITSlots);
const r22ThreeTwoITResult = generatorContext.generate(
  { ...itThreeTwoContext, slots: r22ThreeTwoITSlots },
  r22ThreeTwoITAssignments,
  new Map(),
  null
);
assert.equal(r22ThreeTwoITResult.totalHours, 36);
for (const assignment of r22ThreeTwoITAssignments) {
  assert.equal(r22ThreeTwoITResult.counts[assignment.subjectName], assignment.targetHours);
}

for (const branch of ['IT', 'AIML']) {
  const context = { regulation: 'R22', year: '3', semester: '2', branch };
  const assignments = builderContext.build([{
    subjectCode: 'CS606PW',
    subjectName: internshipSubject,
    facultyKey: 'internship-faculty'
  }], context);
  const slots = days.flatMap(day => periodOrder.map(period => makeScheduleSlot(day, period)));
  generatorContext.setActiveSlots(slots);
  const result = generatorContext.generate({ ...context, slots }, assignments, new Map(), null);
  assert.equal(result.totalHours, branch === 'IT' ? 5 : 2);
  assert.equal(result.counts[internshipSubject], 2);
  if (branch === 'IT') {
    assert.equal(result.counts.SEMINAR, 1);
    assert.equal(result.counts.SPORTS, 1);
    assert.equal(result.counts.LIBRARY, 1);
  }
  assert.equal(result.labMergedCount, 1);
  const internshipStart = slots.find(slot => slot.value === 'INTERNSHIP');
  assert.ok(internshipStart, `${branch} should schedule Internship`);
  const startIndex = periodOrder.indexOf(internshipStart.dataset.period);
  const nextSlot = slots.find(slot =>
    slot.dataset.day === internshipStart.dataset.day &&
    slot.dataset.period === periodOrder[startIndex + 1]);
  assert.ok(nextSlot);
  assert.equal(nextSlot.cell.style.display, 'none');
}

for (const branch of ['IT', 'CSE(AI&ML)']) {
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

  const slots = days.flatMap(day => periodOrder.map(period => makeScheduleSlot(day, period)));
  const occupancy = new Map();
  const result = generatorContext.generate({ ...context, slots }, assignments, occupancy, null);
  assert.equal(result.totalHours, 36);
  for (const assignment of assignments) {
    assert.equal(result.counts[assignment.subjectName], assignment.targetHours);
    const occurrences = slots.filter(slot => slot.value === assignment.displayName);
    if (assignment.subjectName.includes('Project Stage-II')) {
      assert.equal(occurrences.length, days.length, assignment.subjectName);
      assert.ok(occurrences.every(slot =>
        slot.dataset.period === '1:20-2:15' && slot.cell.colSpan === 3),
      'Project Stage-II should be one merged three-period block per day');
    } else {
      assert.equal(occurrences.length, assignment.targetHours, assignment.subjectName);
      assert.equal(new Set(occurrences.map(slot => slot.dataset.day)).size, assignment.targetHours, assignment.subjectName);
      if (assignment.targetHours === 4) {
        assert.ok(new Set(occurrences.map(slot => slot.dataset.period)).size >= 2, assignment.subjectName);
      }
    }
  }
  for (const day of days) {
    const projectSlot = slots.find(slot =>
      slot.dataset.day === day && slot.value === 'Project Stage-II');
    assert.ok(projectSlot, `Project Stage-II should be scheduled on ${branch} ${day}`);
    assert.equal(projectSlot.dataset.period, '1:20-2:15');
    assert.equal(projectSlot.cell.colSpan, 3);
    for (const period of ['2:15-3:10', '3:15-4:10']) {
      const mergedSlot = slots.find(slot => slot.dataset.day === day && slot.dataset.period === period);
      assert.equal(mergedSlot.value, '');
      assert.equal(mergedSlot.cell.style.display, 'none');
    }
  }
  for (const day of days) {
    for (const periodIndex of periodOrder.map((_, index) => index)) {
      const reservedFaculty = [...occupancy.entries()].filter(([, facultyDays]) =>
        facultyDays.get(day)?.has(periodIndex));
      assert.ok(reservedFaculty.length <= 1, `Faculty clash on ${branch} ${day}/${periodIndex}`);
    }
  }

  const blockedSlots = days.flatMap(day => periodOrder.map(period => makeScheduleSlot(day, period)));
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

function makeClassSlots() {
  return days.flatMap(day => periodOrder.map(period => ({
    value: '',
    dataset: { day, period },
    cell: { style: { display: '' }, colSpan: 1 },
    closest() { return this.cell; }
  })));
}

function assertLabEntriesDoNotOverlap(firstSlots, firstLabel, secondSlots, secondLabel) {
  const first = firstSlots.find(slot => slot.value === firstLabel);
  const second = secondSlots.find(slot => slot.value === secondLabel);
  assert.ok(first && second, 'Both lab assignments should be placed');
  if (first.dataset.day === second.dataset.day) {
    const firstStart = periodOrder.indexOf(first.dataset.period);
    const secondStart = periodOrder.indexOf(second.dataset.period);
    assert.ok(firstStart + 1 < secondStart || secondStart + 1 < firstStart, 'Lab periods must not overlap');
  }
}

for (const conflictType of ['room', 'faculty']) {
  const sharedFaculty = conflictType === 'faculty';
  const sharedRoom = conflictType === 'room';
  const facultyOccupancy = new Map();
  const labRoomOccupancy = new Map();
  const labContexts = [
    { year: '2', semester: '2', regulation: 'R25', branch: 'IT' },
    { year: '2', semester: '2', regulation: 'R25', branch: 'IT' }
  ];
  const labSchedules = [
    { subjectName: 'Lab A', displayName: 'Lab A', facultyKey: sharedFaculty ? 'shared-faculty' : 'faculty-a', labRoomNumber: sharedRoom ? 'LAB-1' : 'LAB-A', targetHours: 2, isLab: true, isActivity: false },
    { subjectName: 'Lab B', displayName: 'Lab B', facultyKey: sharedFaculty ? 'shared-faculty' : 'faculty-b', labRoomNumber: sharedRoom ? 'LAB-1' : 'LAB-B', targetHours: 2, isLab: true, isActivity: false }
  ];
  const contextSlots = labContexts.map(() => makeClassSlots());
  for (let index = 0; index < labContexts.length; index += 1) {
    generatorContext.setActiveSlots(contextSlots[index]);
    const result = generatorContext.generate(
      { ...labContexts[index], slots: contextSlots[index] },
      [labSchedules[index]],
      facultyOccupancy,
      labRoomOccupancy
    );
    assert.equal(result.totalHours, 2);
  }
  assertLabEntriesDoNotOverlap(contextSlots[0], 'Lab A', contextSlots[1], 'Lab B');
}

const individualSlots = days.flatMap(day => periodOrder.map(period => ({
  value: '',
  dataset: { day, period },
  cell: { style: { display: '' }, colSpan: 1 }
})));
const sourceSlots = days.flatMap(day => periodOrder.map(period => ({
  value: '',
  dataset: { day, period },
  cell: { style: { display: '' }, colSpan: 1 }
})));
function findSlot(slots, day, period) {
  return slots.find(slot => slot.dataset.day === day && slot.dataset.period === period);
}
findSlot(sourceSlots, 'TUE', '1:20-2:15').value = 'Theory A';
findSlot(sourceSlots, 'THU', '10:30-11:30').value = 'Theory B';
findSlot(sourceSlots, 'FRI', '1:20-2:15').value = 'Lab C';
findSlot(sourceSlots, 'FRI', '1:20-2:15').cell.colSpan = 2;
findSlot(sourceSlots, 'FRI', '2:15-3:10').cell.style.display = 'none';

const hoursField = { id: 'individualTotalHours', value: '', getAttribute() { return null; } };
const facultyField = { id: 'individualFacultyName', value: '', getAttribute() { return null; } };
const cardTitle = { textContent: '' };
const individualCard = {
  slots: individualSlots,
  querySelector() { return cardTitle; }
};
const individualStubs = `
let activeCard;
function buildIndividualFacultySchedules() { return []; }
function ensureIndividualTimeTableCardCount() { return [activeCard]; }
function getIndividualTimeTableSlots(card) { return card.slots; }
function getIndividualTimeTableMetaFields() { return [hoursField, facultyField]; }
function getTimeTableSlotCell(slot) { return slot.cell; }
function resetIndividualTimeTableMerges() {}
function generateIndividualTimeTableSlots() {}
function mergeIndividualSlotWithNextPeriod(slot, value) {
  const index = periodOrder.indexOf(slot.dataset.period);
  const next = activeCard.slots.find(candidate =>
    candidate.dataset.day === slot.dataset.day && candidate.dataset.period === periodOrder[index + 1]);
  if (!next) return false;
  slot.value = value;
  slot.cell.colSpan = 2;
  next.cell.style.display = 'none';
  return true;
}
function setActiveCard(card) { activeCard = card; }
`;
const individualContext = vm.createContext({ hoursField, facultyField });
vm.runInContext(
  `const periodOrder = ${JSON.stringify(periodOrder)};` + individualStubs +
  extractFunction('renderIndividualFacultyTimeTables') +
  '\nglobalThis.setActiveCard = setActiveCard; globalThis.render = renderIndividualFacultyTimeTables;',
  individualContext
);
individualContext.setActiveCard(individualCard);
const copiedHours = individualContext.render([], [{ label: 'III-II IT', slots: sourceSlots }]);
assert.equal(copiedHours, 4);
assert.equal(findSlot(individualSlots, 'TUE', '1:20-2:15').value, 'III-II IT - Theory A');
assert.equal(findSlot(individualSlots, 'THU', '10:30-11:30').value, 'III-II IT - Theory B');
assert.equal(findSlot(individualSlots, 'FRI', '1:20-2:15').value, 'III-II IT - Lab C');
assert.equal(findSlot(individualSlots, 'FRI', '1:20-2:15').cell.colSpan, 2);
assert.equal(findSlot(individualSlots, 'MON', '9:30-10:30').value, '');

const fillerStubs = `
const periodOrder = ${JSON.stringify(periodOrder)};
let activeAssignments = [];
function setAssignments(value) { activeAssignments = value; }
function buildClassAssignments() { return activeAssignments; }
function normalizeClassValue(value) { return String(value || '').trim().toUpperCase(); }
function normalizeSubjectNameForSchedule(value) { return String(value || '').trim().toUpperCase(); }
function isR22FourTwoContext(context) { return context.regulation === 'R22' && context.year === '4' && context.semester === '2'; }
function isProjectStageTwoSubject(value) { return /\\bproject\\s*stage\\s*[-–]?\\s*(?:ii|2)\\b/i.test(value || ''); }
function shuffleTimetableValues(values) { return values.slice(); }
function createFacultyOccupancyMap() { return new Map(); }
function createLabRoomOccupancyMap() { return new Map(); }
function createSubjectPeriodUsageMap() { return new Map(); }
function getTimeTableSlotCell(slot) { return slot.cell; }
function isVisibleFilledClassSlot(slot) { return slot.cell.style.display !== 'none' && Boolean(slot.value.trim()); }
function getComparableSubjectValue(value) { return value; }
function findClassAssignmentByLabel(assignments, value) {
  const key = normalizeSubjectNameForSchedule(value);
  return assignments.find(assignment => normalizeSubjectNameForSchedule(assignment.displayName || assignment.subjectName) === key) || null;
}
function getSlotPeriodIndex(slot) { return periodOrder.indexOf(slot.dataset.period); }
function getClassSlot(day, period, slots) { return slots.find(slot => slot.dataset.day === day && slot.dataset.period === period) || null; }
function getSportsDurationForContext() { return 1; }
function getAssignmentSlotDisplayName(assignment) { return assignment.displayName || assignment.subjectName; }
function reserveSubjectPeriods() {}
function reserveLabRoomPeriods() {}
function reserveFacultyPeriods() {}
function hasFacultyConflict() { return false; }
function hasLabRoomPeriodConflict() { return false; }
function getStandardLabRoomNumber() { return ''; }
function countClassAssignmentHours(context, assignment) {
  const key = normalizeSubjectNameForSchedule(assignment.displayName || assignment.subjectName);
  return context.slots.reduce((total, slot) => {
    if (!isVisibleFilledClassSlot(slot) || normalizeSubjectNameForSchedule(slot.value) !== key) return total;
    return total + (slot.cell.colSpan > 1 ? slot.cell.colSpan : 1);
  }, 0);
}
`;
const fillerContext = vm.createContext({});
vm.runInContext(
  fillerStubs + extractFunction('fillClassBlankSlots') + '\nglobalThis.setAssignments = setAssignments; globalThis.fill = fillClassBlankSlots;',
  fillerContext
);
const fillerSlots = makeClassSlots();
findSlot(fillerSlots, 'MON', '9:30-10:30').value = 'Algorithms';
fillerContext.setAssignments([{
  subjectName: 'Algorithms',
  displayName: 'Algorithms',
  targetHours: 2,
  isLab: false,
  isActivity: false,
  facultyKey: ''
}]);
const filledTheoryHours = fillerContext.fill({ regulation: 'R22', year: '3', semester: '1', slots: fillerSlots }, []);
assert.equal(filledTheoryHours, 1);
assert.equal(findSlot(fillerSlots, 'MON', '10:30-11:30').value, '');
assert.equal(findSlot(fillerSlots, 'TUE', '9:30-10:30').value, 'Algorithms');

const projectFillSlots = makeClassSlots();
findSlot(projectFillSlots, 'MON', '1:20-2:15').value = 'Project Stage-II';
fillerContext.setAssignments([{
  subjectName: 'Project Stage-II',
  displayName: 'Project Stage-II',
  targetHours: 18,
  isLab: false,
  isActivity: true,
  facultyKey: ''
}]);
const filledProjectHours = fillerContext.fill({ regulation: 'R22', year: '4', semester: '2', slots: projectFillSlots }, []);
assert.equal(filledProjectHours, 0);
assert.equal(projectFillSlots.filter(slot => slot.value === 'Project Stage-II').length, 1);

console.log('Subject labels, timetable loads/clashes, individual fallback, and blank-fill spacing pass.');
