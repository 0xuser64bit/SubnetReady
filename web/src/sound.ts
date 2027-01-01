/** Four sounds, made here and silent until somebody asks. Each one means something. */

type Name = "slide" | "punch" | "refuse" | "bell";

export class Sounds {
  private context: AudioContext | null = null;
  on = false;

  toggle(): boolean {
    this.on = !this.on;
    if (this.on) {
      this.context ??= new AudioContext();
      void this.context.resume();
      this.play("punch");
    }
    return this.on;
  }

  play(name: Name): void {
    const context = this.context;
    if (!this.on || context === null) return;
    const now = context.currentTime;
    if (name === "slide") this.hiss(now, 0.16, 2600, 0.05); // Paper over the counter.
    if (name === "punch") {
      // A lever, and then the hole.
      this.tone(now, 150, 48, 0.12, 0.5, "sine");
      this.hiss(now, 0.035, 1900, 0.4);
      this.hiss(now + 0.075, 0.03, 4200, 0.16);
    }
    if (name === "refuse") this.tone(now, 96, 72, 0.16, 0.34, "triangle"); // A rubber stamp.
    if (name === "bell") {
      for (const [ratio, level] of [[1, 0.16], [2.76, 0.07], [5.4, 0.03]] as const) {
        this.tone(now, 1245 * ratio, 1245 * ratio, 1.3 / ratio + 0.2, level, "sine");
      }
    }
  }

  private fade(at: number, length: number, level: number): GainNode {
    const gain = this.context!.createGain();
    gain.gain.setValueAtTime(level, at);
    gain.gain.exponentialRampToValueAtTime(0.0001, at + length);
    gain.connect(this.context!.destination);
    return gain;
  }

  private tone(at: number, from: number, to: number, length: number, level: number, type: OscillatorType): void {
    const source = this.context!.createOscillator();
    source.type = type;
    source.frequency.setValueAtTime(from, at);
    source.frequency.exponentialRampToValueAtTime(to, at + length);
    source.connect(this.fade(at, length, level));
    source.start(at);
    source.stop(at + length);
  }

  private hiss(at: number, length: number, frequency: number, level: number): void {
    const context = this.context!;
    const buffer = context.createBuffer(1, Math.ceil(context.sampleRate * length), context.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < data.length; i += 1) data[i] = Math.random() * 2 - 1;
    const source = context.createBufferSource();
    source.buffer = buffer;
    const filter = context.createBiquadFilter();
    filter.type = "bandpass";
    filter.frequency.value = frequency;
    source.connect(filter);
    filter.connect(this.fade(at, length, level));
    source.start(at);
  }
}
