"""Reviewed, versioned Unity practice build. No career/account context is sent to it."""
import json,os
from pathlib import Path
from fastapi import APIRouter,HTTPException,Request
from fastapi.responses import FileResponse,Response

BUILD_ROOT=Path(__file__).resolve().parent/'unity_training_build'
MANIFEST=json.loads((BUILD_ROOT/'manifest.json').read_text())
router=APIRouter(prefix='/rpg-training',tags=['Unity practice assets'])
TRUSTED_PARENTS=("https://tngos.tngboxinggym.com","https://goldfish-app-jq38z.ondigitalocean.app","http://127.0.0.1:5186","http://localhost:5186")
CSP="; ".join(("default-src 'none'", "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' blob:", "style-src 'self' 'unsafe-inline'", "img-src 'self' data:", "connect-src 'self' blob:", "worker-src 'self' blob:", "media-src 'self' blob:", "frame-ancestors 'self' "+' '.join(TRUSTED_PARENTS), "base-uri 'none'", "form-action 'none'", "object-src 'none'"))

def available():
    return all(os.getenv(k,'1').lower() not in ('0','false','off') for k in ('RPG_ENABLED','RPG_UNITY_TRAINING_ENABLED'))

def training_manifest():
    return {'available':available(),'mode':'standalone_training','build_id':MANIFEST['build_id'],'path':f"/rpg-training/{MANIFEST['build_id']}/index.html",'download_bytes':sum(a['bytes']for a in MANIFEST['assets'].values()),'career_sync':False}

@router.api_route('/{build_id}/{asset_path:path}',methods=['GET','HEAD'])
def asset(build_id:str,asset_path:str,request:Request):
    if not available() or build_id!=MANIFEST['build_id']:raise HTTPException(404,'Training build unavailable')
    entry=MANIFEST['assets'].get(asset_path)
    if entry is None:raise HTTPException(404,'Unknown training asset')
    # Only pre-reviewed manifest entries can be served; there is no upload or arbitrary file access.
    path=BUILD_ROOT/build_id/asset_path
    if not path.is_file():raise HTTPException(404,'Training asset unavailable')
    headers={'Cache-Control':'no-store' if asset_path=='index.html' else 'public, max-age=31536000, immutable',
             'ETag':'"'+entry['sha256']+'"','X-Content-Type-Options':'nosniff','Referrer-Policy':'strict-origin-when-cross-origin',
             'Content-Security-Policy':CSP,'Permissions-Policy':'camera=(), microphone=(), geolocation=(), payment=()'}
    if entry.get('encoding'):headers['Content-Encoding']=entry['encoding']
    if request.headers.get('if-none-match')==headers['ETag'] and asset_path!='index.html':return Response(status_code=304,headers=headers)
    return FileResponse(path,media_type=entry['media_type'],headers=headers)
