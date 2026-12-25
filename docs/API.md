# Laptop and Pi messages

The Pi listens on port 5000. Every route except `/health` needs the header `X-Baxi-Key`, the same value as
`BAXI_KEY`. Without `BAXI_KEY`, the Pi accepts connections only from itself.

| Route | Send | Get back |
| --- | --- | --- |
| `POST /seen` | `{"names": ["Afreen"], "unknown": 0}` | `{"person": "Afreen"}` |
| `POST /activity` | `{"kind": "code", "still": 3}`. `kind` is one of `code write read learn meeting fun other`; `still` is seconds without a key or mouse | 204 |
| `POST /talk` | WAV, 0.3 to 120 seconds | Voice |
| `POST /text` | Plain text | Voice |
| `POST /notice` | JPG, PNG, PDF or Word, up to 40 MB. Optional header `X-File-Name` | Voice |
| `POST /contact` | `{"name": "Prof. Rao", "email": "..."}` | Voice, or 204 |
| `POST /close/<id>` | Nothing | 204. Marks your own task as finished |
| `POST /call/<id>` | Nothing | 204 if Baxi now rings about that task |
| `POST /call/answer` | Nothing | JSON for the voice agent: `variables`, `language`, `hello`, `seconds`. 409 if nothing is ringing |
| `GET /voice/...` | | Sarvam's one-time address for this call, once. Never the key |
| `POST /call/end` | `{"lines": [["me", "..."], ["baxi", "..."]]}` | Voice: what Baxi does next. Nothing is booked without another yes |
| `POST /phone` | Nothing | 204 if Baxi now calls your cell phone, 400 if it can't |
| `POST /state` | `listening` | 204. Baxi looks attentive |
| `GET /events` | | Voice when Baxi starts talking by itself, or 204 |
| `GET /status` | | JSON. Tasks, `colour` and `sarvam` (what each Sarvam product just did) appear only when their owner is alone |
| `POST /new_chat` | Nothing | 204. Forgets the recent talk |
| `GET /report` | | Your week as a web page, only when you're alone |
| `GET /screen.png` | | A copy of the LCD |
| `GET /health` | | `{"ok": true, ...}` |

**Voice** is a WAV with these headers, encoded like web addresses: `X-Transcript` (what Baxi heard), `X-Reply`
(what it says), `X-Emotion` and `X-Language`. If speech fails, the body is empty and the headers still arrive.

The laptop page uses the same routes through `http://localhost:8765/api/...`. `talk_app.py` adds the key. It
refuses requests from other websites, so none can press YES for you, and it doesn't pass on `/seen` or `/activity`.

Try it on the Pi:

```bash
curl -H "X-Baxi-Key: $BAXI_KEY" -H "Content-Type: application/json" \
     -d '{"names":["Afreen"],"unknown":0}' http://127.0.0.1:5000/seen
```
