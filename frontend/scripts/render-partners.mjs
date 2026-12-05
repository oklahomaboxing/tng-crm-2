import { readFile, writeFile, mkdir } from 'node:fs/promises';
const dist = new URL('../dist/', import.meta.url);
const original = await readFile(new URL('index.html', dist), 'utf8');
const title = 'Put Your Business Ringside | TNG Sponsors & Vendors';
const description = 'Become a TNG fight-night sponsor or vendor. Explore Bronze, Silver, Gold and annual Platinum sponsorships, or inquire about a vendor booth.';
const canonical = 'https://tngos.tngboxinggym.com/partners';
const image = 'https://tngos.tngboxinggym.com/images/partnerships/partners-facebook-v1.jpg';
const escape = s => s.replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const tags = [
 ['name','description',description],
 ['property','og:type','website'], ['property','og:site_name','TNG Promotions'],
 ['property','og:title',title], ['property','og:description',description], ['property','og:url',canonical],
 ['property','og:image',image], ['property','og:image:secure_url',image], ['property','og:image:type','image/jpeg'],
 ['property','og:image:width','1200'], ['property','og:image:height','628'],
 ['property','og:image:alt','TNG Promotions: Put your business ringside. Sponsors and vendors. AI-generated boxing event concept.'],
 ['name','twitter:card','summary_large_image'], ['name','twitter:title',title], ['name','twitter:description',description],
 ['name','twitter:image',image], ['name','twitter:image:alt','TNG Promotions sponsor and vendor opportunities; AI-generated event concept.'],
].map(([attribute,key,value])=>`<meta ${attribute}="${key}" content="${escape(value)}">`).join('\n');
const html=original.replace(/<title>[\s\S]*?<\/title>/gi,'').replace(/<meta\b(?=[^>]*\bname=["']description["'])[^>]*>/gi,'')
 .replace('</head>',`<title>${escape(title)}</title>\n<link rel="canonical" href="${canonical}">\n${tags}\n</head>`);
if(!html.includes('og:image')||!html.includes('type="module"'))throw Error('Partner share entry must preserve the app and crawler-readable image metadata');
await mkdir(new URL('partners/',dist),{recursive:true});
await writeFile(new URL('partners/index.html',dist),html);
console.log('Built sponsor/vendor entry with Facebook and large-image social metadata.');
