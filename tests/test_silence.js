// Run:  node tests/test_silence.js     Tests the page's own silence detector.
const fs = require("fs"), path = require("path"), assert = require("assert");
const html = fs.readFileSync(path.join(__dirname, "../laptop/ui/index.html"), "utf8");
const constants = html.match(/const SILENCE[^]*?const NO_SPEECH[^\n]*/)[0];
const SilenceWatch = new Function(constants + "\n" + html.match(/class SilenceWatch \{[^]*?\n\}\n/)[0] + "return SilenceWatch;")();

// parts: [seconds, loudness]. Speech is made bumpy, like real syllables. Returns [result, seconds].
function listen(parts, room = 0.001) {
  let now = 0, k = 0;
  const w = new SilenceWatch(0);
  for (const [seconds, loud] of parts)
    for (const end = now + seconds * 1000; now < end; now += 60) {
      const wobble = 0.85 + 0.3 * Math.abs(Math.sin(k++ * 1.7));
      const syllable = Math.sin(k / 3) > -0.6 ? 1 : 0.1;
      const r = w.hear(Math.max(room * wobble, loud * syllable), now);
      if (r) return [r, now / 1000];
    }
  return ["", now / 1000];
}
const near = (got, result, seconds, name) => { assert.equal(got[0], result, `${name}: ${got}`); if (seconds) assert(Math.abs(got[1] - seconds) < 0.7, `${name}: ${got}`); console.log("ok", name, got[1].toFixed(1) + "s"); };

near(listen([[3, 0.05], [10, 0]]), "finished", 8, "speech then silence");
near(listen([[2, 0.05], [4, 0], [2, 0.05], [10, 0]]), "finished", 13, "a 4 second pause to think does not cut you off");
near(listen([[3, 0.05], [10, 0]], 0.008), "finished", 8, "with a fan running");
near(listen([[3, 0.09], [10, 0]], 0.018), "finished", 8, "with a loud fan");
near(listen([[3, 0.012], [10, 0]]), "finished", 8, "quiet voice");
near(listen([[1, 0], [0.4, 0.05], [10, 0]]), "finished", 6.4, "one short word");
near(listen([[30, 0]]), "nothing", 10, "nothing said");
near(listen([[2, 0], [0.06, 0.3], [30, 0]]), "nothing", 10, "a mouse click is not speech");
near(listen([[40, 0.05]]), "", 40, "long talking is never cut");
// A soft voice that rises and falls, with no pause at all: only the end is silence.
for (const [voice, room, name] of [[0.025, 0.002, "a normal voice"], [0.012, 0.002, "far away"], [0.025, 0.006, "with a fan"]]) {
  const w = new SilenceWatch(0); let result = "", at = 0;
  for (let k = 0, now = 0; now < 30000 && !result; k++, now += 60) {
    const v = now > 2000 && now < 14000 ? voice * (0.35 + 0.65 * Math.abs(Math.sin(k / 3.1))) * (0.55 + 0.45 * Math.sin(k / 27)) : 0;
    result = w.hear(Math.hypot(room * (0.9 + 0.2 * Math.abs(Math.sin(k * 1.7))), v), now); at = now / 1000;
  }
  assert(result === "finished" && at > 17.5 && at < 20, `long sentence, ${name}: ${result} ${at}`); console.log("ok long sentence without a pause,", name, at.toFixed(1) + "s");
}
console.log("ALL PASSED");
