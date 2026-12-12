// Each scene: crop = [x, y, width] in screenshot pixels (2x captures at 1440x900), pan = pixels to scroll down,
// hl = [x, y, w, h] box to highlight, d = seconds. Boxes come from boxes.json, written by cap.js.
window.DUR={outro:3.2};
window.SCENES=[
 {n:'01',title:'Drop in your paper or thesis',sub:'A PDF, or the LaTeX source as a .zip for the notation and number checks.',img:'s2-file.png',crop:[300,240,1600],pan:0,hl:[742,316,1044,173],d:3.2},
 {n:'02',title:'References are checked too',sub:'On by default. Only the reference list is sent, never the paper.',img:'s2-file.png',crop:[300,240,1600],pan:0,hl:[334,553,1452,159],d:3.2},
 {n:'03',title:'Pick your venue',sub:'187 venues. Page and word limits, with a link to the official call.',img:'s3-venue.png',crop:[300,240,1600],pan:0,hl:[334,697,1452,159],d:3.2},
 {n:'04',title:'Help when you want it',sub:'Click any ? to open a short guide: what to enter and which checks it turns on.',img:'s3b-help.png',crop:[1300,0,1580],pan:0,hl:[2090,20,780,520],d:3.6},
 {n:'05',title:'Press Check, start reading',sub:'Fast results come first. The bar at the bottom shows the references still being checked.',img:'s4-running.png',crop:[300,130,1960],pan:0,hl:[1200,1704,480,64],d:4.0},
 {n:'06',title:'Get a readiness score',sub:'Problems that can get you desk-rejected come first, biggest first.',img:'s5-results.png',crop:[300,1500,1500],pan:0,hl:[342,1692,252,128],d:3.4},
 {n:'07',title:'See what gives you away',sub:'Names in the metadata, emails, thanks, links to your GitHub: each with the page, the quote and the fix.',img:'s5-results.png',crop:[300,3000,1500],pan:900,d:4.2},
 {n:'08',title:'Hand it to your AI',sub:'When every check is done, copy the report for ChatGPT, Claude or Gemini, or save it as Markdown.',img:'s5-results.png',crop:[300,5350,1400],pan:0,hl:[330,6115,920,100],d:3.6},
{n:'09',title:'A thesis? Only its references',sub:'Theses and books are spotted from the title page and get the reference check only. One click switches back.',img:'s6-thesis.png',crop:[30,2668,1580],pan:0,hl:[40,2776,1560,145],d:4.0},
];
