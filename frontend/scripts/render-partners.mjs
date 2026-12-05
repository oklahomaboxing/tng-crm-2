import { readFile, writeFile, mkdir } from 'node:fs/promises';
const dist = new URL('../dist/', import.meta.url);
const original = await readFile(new URL('index.html', dist), 'utf8');
const title = 'Put Your Business Ringside | TNG Sponsors & Vendors';
const description = 'Become a TNG fight-night sponsor or vendor. Explore Bronze, Silver, Gold and annual Platinum sponsorships, or inquire about a vendor booth.';
const image = 'https://tngos.tngboxinggym.com/tng-sponsor-preview-v2.jpg';
const alt = 'TNG Promotions: Put your business ringside. Sponsors and vendors. AI-generated boxing event concept.';
const escape = s => s.replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;').replaceAll('>','&gt;');
for (const route of ['partners', 'sponsor-vendors']) {
 const canonical = `https://tngos.tngboxinggym.com/${route}`;
 const tags = [
  ['property','og:type','website'], ['property','og:site_name','TNG Promotions'],
  ['property','og:title',title], ['property','og:description',description], ['property','og:url',canonical],
  ['property','og:image',image], ['property','og:image:url',image], ['property','og:image:secure_url',image],
  ['property','og:image:type','image/jpeg'], ['property','og:image:width','1200'], ['property','og:image:height','628'], ['property','og:image:alt',alt],
  ['name','twitter:card','summary_large_image'], ['name','twitter:title',title], ['name','twitter:description',description],
  ['name','twitter:image',image], ['name','twitter:image:alt',alt], ['name','description',description],
 ].map(([attribute,key,value])=>`<meta ${attribute}="${key}" content="${escape(value)}">`).join('\n');
 const head=`<meta charset="UTF-8">\n${tags}\n<title>${escape(title)}</title>\n<link rel="canonical" href="${canonical}">\n<link rel="image_src" href="${image}">`;
 const html=original.replace(/<title>[\s\S]*?<\/title>/gi,'').replace(/<meta\b(?=[^>]*\bname=["']description["'])[^>]*>/gi,'')
  .replace(/<meta\b[^>]*\bcharset=[^>]*>/gi,'').replace('<head>',`<head>\n${head}`)
  .replace('<body>',`<body><noscript><main><h1>${escape(title)}</h1><p>${escape(description)}</p><img src="${image}" width="1200" height="628" alt="${escape(alt)}"><p>Enable JavaScript to view packages and submit an inquiry.</p></main></noscript>`);
 if(!html.includes('og:image')||!html.includes('type="module"'))throw Error('Partner share entry must preserve app and crawler metadata');
 await mkdir(new URL(`${route}/`,dist),{recursive:true});
 await writeFile(new URL(`${route}/index.html`,dist),html);
}
console.log('Built original and fresh sponsor share entries with early image metadata and non-JavaScript fallback.');
