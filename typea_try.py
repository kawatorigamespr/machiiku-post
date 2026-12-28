"""Makes the film of the next day with invented numbers, to see that everything works here. Nothing is posted or saved."""
import copy, datetime as dt, time
import post, typea as A, typea_core as C, typea_story as T

route, state = C.Route(), copy.deepcopy(post.load('typea_state.json'))
last = state['days'][-1]
last.update(likes=3, reposts=1, votes={'A': 2, 'B': 1})
C.settle(route, state, 3, 1, last['votes'])
last['grade'] = T.grade(state, last['question'], last['adopted'])
C.check(route, state)
day = A.new_day(route, state, (dt.date.fromisoformat(last['date']) + dt.timedelta(1)).isoformat())
t = time.time()
film = A.make_film(route, state, '/tmp')
print(f"::notice::day {day['n']} {day['question']['id']} {film.stat().st_size / 1e6:.1f} MB, {time.time() - t:.0f} s, caption {len(A.caption(day, state))} letters", flush=True)
