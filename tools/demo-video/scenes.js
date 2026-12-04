// Each scene: crop = [x, y, width] in screenshot pixels (2x captures at 1440x900), pan = pixels to scroll down,
// hl = [x, y, w, h] box to highlight, d = seconds.
window.DUR={outro:3.2};
window.SCENES=[
 {n:'01',title:'Drop in your paper',sub:'A PDF, or the LaTeX source as a .zip for the notation and number checks.',img:'s2-file.png',crop:[330,560,1420],pan:0,hl:[435,752,1250,343],d:3.6},
 {n:'02',title:'Pick your venue',sub:'68 conferences and journals, with their page limits and review rules.',img:'s3-venue.png',crop:[330,700,1420],pan:0,hl:[435,1346,756,84],d:3.6},
 {n:'03',title:'Every field explains itself',sub:'The panel on the right says what each step is for and which checks it turns on.',img:'s3b-identity.png',crop:[1000,440,1600],pan:0,hl:[1785,470,790,400],d:4},
 {n:'04',title:'Get a readiness score',sub:'Problems that can get you desk-rejected come first, biggest first.',img:'s4-results.png',crop:[320,3160,1420],pan:0,hl:[340,3205,250,140],d:4},
 {n:'05',title:'Fix every finding',sub:'Each problem shows where it is, the quoted text, and how to fix it.',img:'s4-results.png',crop:[320,4900,1420],pan:900,d:4.6},
 {n:'06',title:'Hand it to your AI',sub:'Copy the report for ChatGPT, Claude or Gemini, or save it as Markdown.',img:'s4-results.png',crop:[320,4440,1420],pan:0,hl:[340,4555,910,95],d:3.6},
];
