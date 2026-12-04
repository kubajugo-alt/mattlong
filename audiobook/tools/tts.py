import json, hashlib, os, subprocess, concurrent.futures as cf, sys, time
from segs import V
S = json.load(open('segs.json'))
def key(s): return hashlib.sha1((s['sp'] + '|' + s['text']).encode()).hexdigest()[:12]
def tts(s):
    f = f"vo/{key(s)}.mp3"
    if os.path.exists(f) and os.path.getsize(f) > 2000: return f, 'cached'
    body = json.dumps({'text': s['text'], 'model_id': 'eleven_v4'})
    for a in range(4):
        r = subprocess.run(['curl', '-s', '-o', f, '-w', '%{http_code}', '-X', 'POST', f"https://api.elevenlabs.io/v1/text-to-speech/{V[s['sp']]}?output_format=mp3_44100_192",
                            '-H', 'Content-Type: application/json', '--data-binary', '@-'], input=body.encode(), capture_output=True)
        code = r.stdout.decode()
        if code == '200' and os.path.getsize(f) > 2000: return f, 'ok'
        time.sleep(3 * (a + 1))
    return f, 'FAIL ' + code + ' ' + open(f, 'rb').read()[:200].decode(errors='replace')
todo = [s for s in S if s.get('text')]
for s in todo: s['file'] = f"vo/{key(s)}.mp3"
with cf.ThreadPoolExecutor(4) as ex:
    res = list(ex.map(tts, todo))
bad = [r for r in res if r[1].startswith('FAIL')]
print(len(res), 'done,', len(bad), 'failed'); [print(b) for b in bad[:5]]
json.dump(S, open('segs.json', 'w'), indent=0, ensure_ascii=False)
