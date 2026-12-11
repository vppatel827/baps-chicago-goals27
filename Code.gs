/**
 * 2027 Goals Workshop: forms and results helper.
 * Bound to the workshop spreadsheet (Extensions > Apps Script).
 * Adds a "Workshop" menu to the sheet. Run the menu items in order.
 */

var TAB = {
  control: 'Control',
  ideas: 'Ideas',
  results: 'Results',
  ideaResp: 'Idea Responses',
  scoreResp: 'Score Responses',
  planResp: 'Plan Responses',
  finalResults: 'Final Results'
};

var DEPARTMENTS = ['BKY Admins', 'Satsang Admins', 'CA/PA/Comm Admins', 'Services Admins', 'Admin Secretaries', 'Network Admins', 'Operations Admins'];
var WINGS = ['eAdmins', 'iAdmins'];
var GOAL1 = 'Increase BAPS Chicago Satsangis by 500';
var GOAL2 = 'Satsangu Vātāvaran Jamāviye';
var IDEA_ROWS = 24;      // rows 2..25 on the Ideas tab
var RESULT_COLS = 10;    // A..J on the Results tab

function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('Workshop')
    .addItem('1. Set up idea and plan forms', 'setupForms')
    .addItem('2. Build scoring form from Ideas', 'buildScoringForm')
    .addItem('3. Close scoring and freeze results', 'closeScoring')
    .addSeparator()
    .addItem('Reopen scoring', 'reopenScoring')
    .addItem('Let the display page read this sheet', 'shareForDisplay')
    .addItem('Show form links and sheet ID', 'showLinks')
    .addToUi();
}

/* ---------- small helpers ---------- */

function props_() { return PropertiesService.getDocumentProperties(); }

function sheet_(name) {
  var sh = SpreadsheetApp.getActive().getSheetByName(name);
  if (!sh) { throw new Error('The tab "' + name + '" is missing.'); }
  return sh;
}

function shortLink_(form) {
  var url = form.getPublishedUrl();
  try { return form.shortenFormUrl(url); } catch (e) { return url; }
}

function setControl_(col, value) {
  sheet_(TAB.control).getRange(2, col).setValue(value);
}

// Sends a form's answers to a new tab in this spreadsheet and names that tab.
// An empty placeholder tab with the same name is replaced.
function linkFormSheet_(form, finalName) {
  var ss = SpreadsheetApp.getActive();
  var before = {};
  ss.getSheets().forEach(function (s) { before[s.getSheetId()] = true; });
  var old = ss.getSheetByName(finalName);
  var oldIndex = old ? old.getIndex() : ss.getSheets().length + 1;

  form.setDestination(FormApp.DestinationType.SPREADSHEET, ss.getId());

  var found = null;
  for (var i = 0; i < 20 && !found; i++) {
    SpreadsheetApp.flush();
    var sheets = ss.getSheets();
    for (var j = 0; j < sheets.length; j++) {
      var s = sheets[j];
      var url = null;
      try { url = s.getFormUrl(); } catch (e) { url = null; }
      if ((url && url.indexOf(form.getId()) >= 0) || !before[s.getSheetId()]) { found = s; break; }
    }
    if (!found) { Utilities.sleep(1000); }
  }
  if (!found) { throw new Error('The answers tab for "' + finalName + '" did not appear. Try again.'); }

  if (old && old.getSheetId() !== found.getSheetId()) { ss.deleteSheet(old); }
  found.setName(finalName);
  ss.setActiveSheet(found);
  ss.moveActiveSheet(Math.min(oldIndex, ss.getSheets().length));
  return found;
}

/* ---------- 1. idea form and plan form ---------- */

function setupForms() {
  var ui = SpreadsheetApp.getUi();
  if (props_().getProperty('ideaFormId')) {
    var again = ui.alert('Forms already exist',
      'The idea and plan forms were already created. Create new ones? Answers already collected stay in the old forms.',
      ui.ButtonSet.YES_NO);
    if (again !== ui.Button.YES) { return; }
  }

  var idea = createIdeaForm_();
  var plan = createPlanForm_();
  linkFormSheet_(idea, TAB.ideaResp);
  linkFormSheet_(plan, TAB.planResp);

  props_().setProperty('ideaFormId', idea.getId());
  props_().setProperty('planFormId', plan.getId());
  setControl_(1, shortLink_(idea));
  setControl_(2, shortLink_(plan));

  ui.alert('Forms are ready',
    'Idea form: ' + shortLink_(idea) + '\nPlan form: ' + shortLink_(plan) +
    '\n\nThe display page shows both as QR codes.', ui.ButtonSet.OK);
}

function createIdeaForm_() {
  var f = FormApp.create('2027 Goals Workshop: submit your group\'s ideas');
  f.setDescription(
    'Scribe only: submit your group\'s main ideas (3 each, Operations groups 2).\n\n' +
    'Goal 1: ' + GOAL1 + '\nGoal 2: ' + GOAL2 + '\n\n' +
    'Submitting again for the same department replaces your earlier answer, until scoring starts.');
  f.setConfirmationMessage('Thank you. Your ideas are in.');
  f.setCollectEmail(false);
  f.setAllowResponseEdits(false);
  f.setShowLinkToRespondAgain(true);

  f.addListItem().setTitle('Department').setChoiceValues(DEPARTMENTS).setRequired(true);
  for (var n = 1; n <= 3; n++) {
    f.addParagraphTextItem().setTitle('Idea ' + n)
      .setHelpText(n === 3 ? 'Operations groups can leave this blank.' : 'Write the idea in one or two sentences.')
      .setRequired(n <= 2);
    f.addTextItem().setTitle('Who will lead it (Idea ' + n + ')');
    f.addTextItem().setTitle('Help we need from others (Idea ' + n + ')');
  }
  f.addParagraphTextItem()
    .setTitle('Operations only: what each Operations department can offer')
    .setHelpText('Optional. List what each Operations department can offer to help other groups.');
  return f;
}

function createPlanForm_() {
  var f = FormApp.create('2027 Goals Workshop: wing gameplan');
  f.setDescription(
    'One scribe per wing. Submit one answer for each of the top 5 ideas, then one more for requests and check-ins.\n' +
    'Goal 1: ' + GOAL1 + '\nGoal 2: ' + GOAL2);
  f.setConfirmationMessage('Thank you. Your plan is saved. Submit another for the next idea.');
  f.setCollectEmail(false);
  f.setAllowResponseEdits(false);
  f.setShowLinkToRespondAgain(true);

  f.addListItem().setTitle('Wing').setChoiceValues(WINGS).setRequired(true);
  f.addListItem().setTitle('Idea')
    .setChoiceValues(['Idea 1 (top ranked)', 'Idea 2', 'Idea 3', 'Idea 4', 'Idea 5',
      'Requests and check-ins for our whole wing'])
    .setRequired(true);
  f.addParagraphTextItem().setTitle('Who will lead it')
    .setHelpText('One named person.');
  f.addParagraphTextItem().setTitle('Who will help');
  f.addParagraphTextItem().setTitle('First step in the next 30 days')
    .setHelpText('Include a date.');
  f.addParagraphTextItem().setTitle('How will we know it is working')
    .setHelpText('Include a number if you can.');
  f.addParagraphTextItem().setTitle('What we need from the other wing or from Operations')
    .setHelpText('Fill this in only when you choose "Requests and check-ins".');
  f.addParagraphTextItem().setTitle('How often we will check in')
    .setHelpText('Fill this in only when you choose "Requests and check-ins".');
  return f;
}

/* ---------- 2. scoring form ---------- */

function readIdeas_() {
  var vals = sheet_(TAB.ideas).getRange(2, 1, IDEA_ROWS, 3).getValues();
  var out = [];
  vals.forEach(function (r) {
    var text = String(r[2] || '').trim();
    if (text !== '' && r[0] !== '') {
      out.push({ number: r[0], dept: String(r[1] || '').trim(), text: text });
    }
  });
  return out;
}

function buildScoringForm() {
  var ui = SpreadsheetApp.getUi();
  var ideas = readIdeas_();
  if (ideas.length === 0) {
    ui.alert('No ideas yet', 'The Ideas tab is empty. Wait for the groups to submit, then try again.', ui.ButtonSet.OK);
    return;
  }
  if (props_().getProperty('scoringFormId')) {
    var again = ui.alert('Scoring form exists',
      'A scoring form was already built. Build a new one? People would have to use the new link.',
      ui.ButtonSet.YES_NO);
    if (again !== ui.Button.YES) { return; }
  }
  var ok = ui.alert('Lock the ideas?',
    ideas.length + ' ideas will go into the scoring form, and the Ideas tab will be locked (no more changes from new idea submissions). Continue?',
    ui.ButtonSet.YES_NO);
  if (ok !== ui.Button.YES) { return; }

  var labels = ideas.map(function (it) {
    return it.number + '. ' + it.text + (it.dept ? ' (' + it.dept + ')' : '');
  });

  var f = FormApp.create('2027 Goals Workshop: score the ideas');
  f.setDescription(
    'Goal 1: ' + GOAL1 + '\nGoal 2: ' + GOAL2 + '\n\n' +
    'Score every idea two ways. Pick 1, 3 or 5 each time.\n' +
    'People: how many people would this idea help?\n' +
    'Growth: how much would it help each person grow in satsang?\n\n' +
    'Only the last answer from each name counts.');
  f.setConfirmationMessage('Thank you. Your scores are in. Watch the screen for the top 5.');
  f.setCollectEmail(false);
  f.setAllowResponseEdits(false);
  f.setShowLinkToRespondAgain(false);

  f.addTextItem().setTitle('Your first name and last initial')
    .setHelpText('Example: Amit P. If someone in the room has the same name, add a 2 (Amit P 2).')
    .setRequired(true);

  f.addSectionHeaderItem().setTitle('Score 1: People')
    .setHelpText('How many people would this idea help? 1 = a few, 3 = some, 5 = many.');
  f.addGridItem().setTitle('People').setRows(labels).setColumns(['1', '3', '5']).setRequired(true);

  f.addSectionHeaderItem().setTitle('Score 2: Growth')
    .setHelpText('How much would it help each person grow in satsang? 1 = a little, 3 = some, 5 = a lot.');
  f.addGridItem().setTitle('Growth').setRows(labels).setColumns(['1', '3', '5']).setRequired(true);

  linkFormSheet_(f, TAB.scoreResp);

  // Lock the idea list: turn the formulas into plain values.
  var ideasSheet = sheet_(TAB.ideas);
  var range = ideasSheet.getRange(2, 1, IDEA_ROWS, 7);
  range.setValues(range.getValues());

  props_().setProperty('scoringFormId', f.getId());
  setControl_(3, shortLink_(f));
  setControl_(4, 'Open');

  ui.alert('Scoring form is ready',
    'Link: ' + shortLink_(f) + '\n\nThe display page shows it as a QR code on the scoring screen.', ui.ButtonSet.OK);
}

/* ---------- 3. close scoring and freeze results ---------- */

function closeScoring() {
  var ui = SpreadsheetApp.getUi();
  var ok = ui.alert('Close scoring?',
    'The scoring form stops accepting answers and the current ranking is saved as final.',
    ui.ButtonSet.YES_NO);
  if (ok !== ui.Button.YES) { return; }

  var id = props_().getProperty('scoringFormId');
  if (id) { FormApp.openById(id).setAcceptingResponses(false); }

  SpreadsheetApp.flush();
  var res = sheet_(TAB.results).getRange(1, 1, IDEA_ROWS + 1, RESULT_COLS).getValues();
  var header = res[0];
  var rows = res.slice(1).filter(function (r) { return String(r[2]).trim() !== '' && r[9] !== ''; });
  rows.sort(function (a, b) { return a[9] - b[9]; });

  var fin = sheet_(TAB.finalResults);
  fin.clear();
  var out = [header].concat(rows);
  fin.getRange(1, 1, out.length, RESULT_COLS).setValues(out);
  fin.getRange(1, 1, 1, RESULT_COLS).setFontWeight('bold');
  setControl_(4, 'Closed');

  ui.alert('Scoring closed', rows.length + ' ideas ranked. The display page can now reveal the top 5.', ui.ButtonSet.OK);
}

function reopenScoring() {
  var id = props_().getProperty('scoringFormId');
  if (id) { FormApp.openById(id).setAcceptingResponses(true); }
  var fin = sheet_(TAB.finalResults);
  var last = fin.getLastRow();
  if (last > 1) { fin.getRange(2, 1, last - 1, fin.getMaxColumns()).clearContent(); }
  setControl_(4, 'Open');
  SpreadsheetApp.getUi().alert('Scoring is open again.');
}

/* ---------- display page access ---------- */

function shareForDisplay() {
  var ui = SpreadsheetApp.getUi();
  var ok = ui.alert('Let the display page read this sheet?',
    'Anyone who has the link to this sheet will be able to view it (not edit). ' +
    'The display page needs this to show ideas, scores and plans. Continue?',
    ui.ButtonSet.YES_NO);
  if (ok !== ui.Button.YES) { return; }
  var file = DriveApp.getFileById(SpreadsheetApp.getActive().getId());
  file.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
  ui.alert('Done', 'Sheet ID for the display page:\n' + SpreadsheetApp.getActive().getId(), ui.ButtonSet.OK);
}

function showLinks() {
  var sh = sheet_(TAB.control);
  var v = sh.getRange(2, 1, 1, 4).getValues()[0];
  SpreadsheetApp.getUi().alert('Links',
    'Idea form: ' + v[0] + '\nPlan form: ' + v[1] + '\nScoring form: ' + v[2] + '\nStatus: ' + v[3] +
    '\n\nSheet ID: ' + SpreadsheetApp.getActive().getId(),
    SpreadsheetApp.getUi().ButtonSet.OK);
}
