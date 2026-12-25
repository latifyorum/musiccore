/* Play existing note events from the local instrument banks. */
const Samples = (() => {
  const decoded = new WeakMap();

  async function prepare(context, instrument, pitches) {
    await context.resume();
    const manifest = await fetch(`/samples/${instrument}/samples.json`, {cache: "no-store"});
    if (!manifest.ok) throw new Error("sample manifest");
    const bank = new Map();
    for (const [root, layer, url] of await manifest.json()) {
      if (!bank.has(root)) bank.set(root, []);
      const layers = bank.get(root);
      (layers[layer] ??= []).push(url);
    }
    const roots = [...bank.keys()].sort((a, b) => a - b);
    if (!roots.length) throw new Error("empty sample bank");

    const sampleFor = new Map([...new Set(pitches)].map(pitch => [
      pitch, roots.reduce((best, root) => Math.abs(pitch - root) < Math.abs(pitch - best) ? root : best)
    ]));
    if (!decoded.has(context)) decoded.set(context, new Map());
    const buffers = decoded.get(context);
    const urls = [...new Set(sampleFor.values())].flatMap(root => bank.get(root).flat());
    const ready = new Map(await Promise.all(urls.map(async url => {
      if (!buffers.has(url)) {
        buffers.set(url, (async () => {
          const response = await fetch(url);
          if (!response.ok) throw new Error("sample");
          return context.decodeAudioData(await response.arrayBuffer());
        })().catch(error => {
          buffers.delete(url);
          throw error;
        }));
      }
      return [url, await buffers.get(url)];
    })));

    const roundRobin = new Map();
    return (output, pitch, time, duration, level, velocity = 75) => {
      const root = sampleFor.get(pitch);
      const layers = bank.get(root);
      const layer = Math.min(layers.length - 1, Math.floor(velocity * layers.length / 128));
      const takes = layers[layer];
      const key = `${pitch}:${layer}`;
      const take = roundRobin.get(key) ?? 0;
      roundRobin.set(key, (take + 1) % takes.length);
      const source = context.createBufferSource();
      const envelope = context.createGain();
      const release = .09;
      source.buffer = ready.get(takes[take]);
      source.playbackRate.value = 2 ** ((pitch - root) / 12);
      envelope.gain.setValueAtTime(0, time);
      envelope.gain.linearRampToValueAtTime(level, time + .002);
      envelope.gain.setTargetAtTime(0, time + Math.max(duration, .002), release / 4);
      source.connect(envelope).connect(output);
      source.onended = () => { source.disconnect(); envelope.disconnect(); };
      source.start(time);
      source.stop(time + duration + release);
      return source;
    };
  }

  function error(turkish) {
    return turkish
      ? "Enstrüman örnekleri yüklenemedi."
      : "Could not load the instrument samples.";
  }

  return {prepare, error};
})();
