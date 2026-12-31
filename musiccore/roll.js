/* Shared piano roll. Time is measured in the module's integer grid units. */
const PianoRoll = (() => {
  const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
  const names = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"];
  const name = pitch => names[pitch % 12] + (Math.floor(pitch / 12) - 1);
  const editors = new WeakMap();
  const resize = new ResizeObserver(entries => entries.forEach(({target}) => editors.get(target)()));

  function attach(canvas, {change, makeNote, color}) {
    const controls = document.createElement("div");
    controls.className = "roll-controls";
    const hint = document.createElement("span");
    const remove = document.createElement("button");
    remove.type = "button";
    const status = document.createElement("span");
    status.className = "roll-status";
    status.setAttribute("aria-live", "polite");
    controls.append(hint, remove, status);
    canvas.parentElement.before(controls);
    canvas.classList.add("piano-roll");
    canvas.tabIndex = 0;

    const cursor = document.createElement("span");
    cursor.className = "roll-playhead";
    cursor.hidden = true;
    canvas.parentElement.classList.add("roll-surface");
    canvas.after(cursor);

    const top = 22, left = 34;
    let state, selected, gesture, box, position;

    function playhead(time) {
      position = time;
      cursor.hidden = !box || time == null || time < 0 || time > state.total;
      if (!cursor.hidden) cursor.style.left = left + time * box.unit + "px";
    }

    function draw(next = state) {
      if (state !== next) {
        cancel();
        state = next;
        selected = null;
      }
      controls.hidden = !state;
      if (!state) { box = null; playhead(null); return; }
      hint.textContent = Studio.tr("Boş hücreye dokun veya tıkla · Sürükleyerek taşı",
        "Tap or click an empty cell · Drag to move");
      remove.textContent = Studio.tr("Notayı sil", "Delete note");
      remove.disabled = !selected;
      canvas.setAttribute("aria-label", Studio.tr("Piyano rulosu", "Piano roll"));

      const {clientWidth: width, clientHeight: height} = canvas;
      if (width <= left || height <= top) { box = null; playhead(position); return; }
      const scale = devicePixelRatio || 1;
      canvas.width = Math.round(width * scale);
      canvas.height = Math.round(height * scale);
      const g = canvas.getContext("2d");
      g.scale(scale, scale);
      const notes = state.notes;
      if (!state.range) {
        let low = notes.length ? 127 : state.center, high = notes.length ? 0 : state.center;
        for (const note of notes) {
          low = Math.min(low, note.pitch);
          high = Math.max(high, note.pitch);
        }
        const pad = Math.max(2, Math.ceil((12 - high + low) / 2));
        state.range = [clamp(low - pad, 0, 115), clamp(high + pad, 12, 127)];
      }
      const [low, high] = state.range;
      const row = (height - top) / (high - low + 1), unit = (width - left) / state.total;
      box = {width, height, low, high, row, unit};
      const x = start => left + start * unit;
      const y = pitch => top + (high - pitch) * row;
      g.font = "11px system-ui";
      for (let pitch = low; pitch <= high; pitch++) {
        const black = [1, 3, 6, 8, 10].includes(pitch % 12);
        g.fillStyle = black ? "#1c2025" : "#272c33";
        g.fillRect(0, y(pitch), left - 1, row);
        if (black) g.fillRect(left, y(pitch), width - left, row);
        if (pitch % 12 === 0 && row >= 7) {
          g.fillStyle = "#adb4be";
          g.fillText(name(pitch), 4, y(pitch) + row * .82);
        }
      }
      const spacing = state.grid * unit >= 8 ? state.grid : state.beat;
      const line = spacing * Math.max(1, Math.ceil(5 / (spacing * unit)));
      for (let start = 0; start < state.total; start += line) {
        g.fillStyle = start % state.beat === 0 ? "#50565f" : "#30343a";
        g.fillRect(x(start), top, 1, height - top);
      }
      g.fillStyle = "#adb4be";
      for (const marker of state.markers) g.fillText(marker.label, x(marker.start) + 4, 15);
      for (const original of notes) {
        const note = gesture?.note === original && gesture.preview ? gesture.preview : original;
        const w = Math.max(3, note.length * unit - 1);
        const h = Math.max(1, row - 1);
        g.fillStyle = color(note);
        g.fillRect(x(note.start), y(note.pitch), w, h);
        if (original === selected) {
          g.strokeStyle = "#fff";
          g.strokeRect(x(note.start) + .5, y(note.pitch) + .5, w - 1, Math.max(0, h - 1));
        }
        if (row >= 12 && w >= 25) {
          g.fillStyle = "#15171a";
          g.fillText(name(note.pitch), x(note.start) + 3, y(note.pitch) + row - 2);
        }
      }
      playhead(position);
    }

    function point(event) {
      const rect = canvas.getBoundingClientRect();
      const x = event.clientX - rect.left, y = event.clientY - rect.top;
      const time = (x - left) / box.unit;
      const pitch = box.high - Math.floor((y - top) / box.row);
      return {time, pitch, inside: x >= left && x < box.width && y >= top && y < box.height};
    }

    function hit({time, pitch}) {
      return state.notes.findLast(note => note.pitch === pitch && note.start <= time &&
        time < note.start + Math.max(note.length, 3 / box.unit));
    }

    function fits(note, original) {
      return !state.notes.some(other => other !== original && other.pitch === note.pitch &&
        other.channel === note.channel && note.start < other.start + other.length &&
        other.start < note.start + note.length);
    }

    function commit(note) {
      status.textContent = note ? name(note.pitch) : Studio.tr("Nota silindi", "Note deleted");
      change(state);
      draw();
    }

    function erase(note) {
      if (!note) return;
      cancel();
      state.notes.splice(state.notes.indexOf(note), 1);
      selected = null;
      commit(null);
    }

    function cancel() {
      if (!gesture) return;
      const {id} = gesture;
      gesture = null;
      if (canvas.hasPointerCapture(id)) canvas.releasePointerCapture(id);
    }

    function move(event) {
      const target = point(event);
      if (!gesture.note || !target.inside) { gesture.preview = null; return; }
      const {note, origin} = gesture;
      const shift = Math.round((target.time - origin.time) / state.grid);
      const start = shift ? clamp(Math.round(note.start / state.grid + shift) * state.grid, 0,
        Math.floor((state.total - note.length) / state.grid) * state.grid) : note.start;
      const preview = {...note, pitch: target.pitch, start};
      gesture.preview = fits(preview, note) ? preview : null;
    }

    canvas.addEventListener("pointerdown", event => {
      if (!box || !event.isPrimary || event.button !== 0 || gesture) return;
      const origin = point(event);
      if (!origin.inside) return;
      canvas.focus({preventScroll: true});
      selected = hit(origin);
      gesture = {id: event.pointerId, origin, note: selected};
      canvas.setPointerCapture(event.pointerId);
      draw();
    });
    canvas.addEventListener("pointermove", event => {
      if (!box || gesture?.id !== event.pointerId) return;
      move(event);
      draw();
    });
    canvas.addEventListener("pointerup", event => {
      if (gesture?.id !== event.pointerId) return;
      if (box) move(event);
      const {note, preview, origin} = gesture;
      const inside = box && point(event).inside;
      cancel();
      if (inside && !note) {
        const start = Math.floor(origin.time / state.grid) * state.grid;
        const added = makeNote(origin.pitch, start, Math.min(state.grid, state.total - start));
        if (fits(added)) {
          state.notes.push(added);
          selected = added;
          return commit(added);
        }
      }
      if (preview && (preview.pitch !== note.pitch || preview.start !== note.start)) {
        Object.assign(note, preview);
        return commit(note);
      }
      draw();
    });
    for (const type of ["pointercancel", "lostpointercapture"]) {
      canvas.addEventListener(type, event => {
        if (gesture?.id === event.pointerId) { cancel(); draw(); }
      });
    }
    canvas.addEventListener("contextmenu", event => {
      if (!box) return;
      const target = point(event);
      if (!target.inside) return;
      event.preventDefault();
      erase(hit(target));
    });
    remove.addEventListener("click", () => { canvas.focus({preventScroll: true}); erase(selected); });
    canvas.addEventListener("keydown", event => {
      if (!selected) return;
      if (["Delete", "Backspace"].includes(event.key)) {
        event.preventDefault();
        erase(selected);
      }
    });
    editors.set(canvas, draw);
    resize.observe(canvas);
    return {
      draw, playhead,
      dispose() { cancel(); resize.unobserve(canvas); controls.remove(); cursor.remove(); }
    };
  }

  // The generators write standard MIDI files with initial zero-time metadata.
  // Keep that metadata and any untouched tracks, and replace only edited tracks.
  function midi(bytes, patches) {
    const data = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const ticksPerBeat = data.getUint16(12);
    let offset = 8 + data.getUint32(4);
    const parts = [bytes.subarray(0, offset)];
    const count = data.getUint16(10);

    function variable(value) {
      const encoded = [value % 128];
      for (value = Math.floor(value / 128); value; value = Math.floor(value / 128)) {
        encoded.unshift(value % 128 + 128);
      }
      return encoded;
    }

    for (let track = 0; track < count; track++) {
      const end = offset + 8 + data.getUint32(offset + 4);
      const patch = patches.get(track);
      if (!patch) {
        parts.push(bytes.subarray(offset, end));
      } else {
        let index = offset + 8;
        while (bytes[index] === 0 && bytes[index + 1] === 0xff && bytes[index + 2] !== 0x2f) {
          index += 3;
          let length = 0, digit;
          do {
            digit = bytes[index++];
            length = length * 128 + (digit & 127);
          } while (digit & 128);
          index += length;
        }
        const {notes, beat, velocity} = patch;
        const events = [];
        for (const note of notes) {
          const channel = note.channel ?? 0;
          const start = Math.round(note.start * ticksPerBeat / beat);
          const end = Math.round((note.start + note.length) * ticksPerBeat / beat);
          events.push({tick: start, on: true, channel, pitch: note.pitch, velocity: velocity(note)});
          events.push({tick: Math.max(start + 1, end), on: false, channel, pitch: note.pitch, velocity: 0});
        }
        events.sort((a, b) => a.tick - b.tick || Number(a.on) - Number(b.on) || a.pitch - b.pitch);
        let tick = 0;
        const body = [];
        for (const event of events) {
          body.push(...variable(event.tick - tick), (event.on ? 0x90 : 0x80) | event.channel,
            event.pitch, event.velocity);
          tick = event.tick;
        }
        body.push(0, 0xff, 0x2f, 0);
        const metadata = bytes.subarray(offset + 8, index);
        const header = bytes.slice(offset, offset + 8);
        new DataView(header.buffer).setUint32(4, metadata.length + body.length);
        parts.push(header, metadata, Uint8Array.from(body));
      }
      offset = end;
    }
    return new Blob(parts, {type: "audio/midi"});
  }

  return {attach, midi};
})();
