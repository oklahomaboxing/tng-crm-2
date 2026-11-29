import{readFile,writeFile,mkdir}from'node:fs/promises';
const index=new URL('../dist/index.html',import.meta.url),folder=new URL('../dist/rpg/',import.meta.url);
let html=await readFile(index,'utf8');
html=html.replace(/<title>[\s\S]*?<\/title>/i,'<title>TNG RPG: Earned Not Given</title>').replace(/<meta\s+name="description"[\s\S]*?>/i,'<meta name="description" content="Create a fictional boxer, train, fight AI opponents and build a saved career in TNG RPG: Earned Not Given." />');
html=html.replace('</head>','<meta property="og:title" content="TNG RPG: Earned Not Given" /><meta property="og:description" content="Every champion starts somewhere. A fictional single-player boxing career." /><meta property="og:type" content="website" /></head>');
await mkdir(folder,{recursive:true});await writeFile(new URL('index.html',folder),html);console.log('Built dedicated /rpg entry using the shared application bundle.');
