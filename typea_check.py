"""Read-only: can this connection read likes, reposts and comments? Prints numbers and permission names, never names of people."""
import json
import post
from tiktok import note

def show(what, f):
    try:
        note(what + ': ' + json.dumps(f(), ensure_ascii=False)[:900])
    except Exception as e:
        note(f'{what}: {type(e).__name__} {str(e)[:500]}', 'warning')

show('permissions', lambda: [p['permission'] + '=' + p['status'] for p in post.api('me/permissions')['data']])
ig = post.account()
media = post.api(ig + '/media?fields=id,media_type,timestamp,like_count,comments_count,reposts_count&limit=8')['data']
show('media', lambda: [{k: v for k, v in m.items() if k != 'id'} for m in media])
if media:
    top = max(media, key=lambda m: m.get('comments_count', 0))
    def comments():
        d = post.api(top['id'] + '/comments?fields=id,text,timestamp,username,from&limit=5')['data']
        return {'comments_count': top.get('comments_count'), 'read': len(d), 'fields': sorted({k for c in d for k in c})}
    show('comments', comments)
