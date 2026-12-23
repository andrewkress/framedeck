import argparse, signal, logging
from pathlib import Path
from threading import Event
from concurrent.futures import ThreadPoolExecutor
from .config import load
from .runtime.engine import Engine
from .display import encode
from .display.gallery import gallery
from .ui import Image, ImageDraw, BG, CYAN, font


def export(engine, path):
    path.mkdir(exist_ok=True, parents=True)
    now = engine.wall(engine.start)
    engine.refresh(engine.start, now)
    for job in list(engine.jobs.values()):
        try:
            job.result()
        except Exception:
            pass  # refresh records errors and preserves cached data
    engine.refresh(engine.start, now)
    alert = engine.alert_color(now)
    slides = []
    hidden = 0
    for key, (_, _, _, sources) in engine.views.items():
        samples = [engine.samples[x] for x in sources if x in engine.samples]
        try:
            stale = frozenset(x for x in sources if engine.is_stale(x, now))
            _, image = engine.render(
                key,
                samples,
                bool(stale),
                now,
                alert,
                stale_sources=stale,
            )
        except Exception as exc:
            logging.error("%s export failed: %s", key, type(exc).__name__)
            continue
        if image is None:
            hidden += 1
            continue
        slides.append(engine.views[key][2])
        image.save(path / (key + ".png"))
        print(path / (key + ".png"))

    if slides:
        gallery(path, slides)
    if len(slides) + hidden != len(engine.rotation.slides):
        raise SystemExit("Incomplete export")


def run(engine, output, preview, stop):
    status = Image.new("RGB", (480, 320), BG)
    ImageDraw.Draw(status).text(
        (240, 160),
        "FrameDeck  •  Waiting for slides",
        fill=CYAN,
        font=font(18, True),
        anchor="mm",
    )
    if not preview:
        status = encode(status)
    last = None
    pending = None
    with ThreadPoolExecutor(1, thread_name_prefix="writer") as writer:
        while not stop.is_set():
            if preview:
                output.root.update()
            frame = engine.tick() or status
            if pending and pending.done():
                pending.result()
                pending = None
            if not pending and frame is not last and (preview or frame != last):
                if preview:
                    output.show(frame)
                else:
                    pending = writer.submit(output.show, frame)
                last = frame
            stop.wait(0.05 if preview else 0.15)
        if pending:
            pending.result()


def main():
    parser = argparse.ArgumentParser(prog="framedeck")
    parser.add_argument("-c", "--config", default="/etc/framedeck/config.yaml")
    parser.add_argument("--demo", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true")
    mode.add_argument("--export", type=Path, metavar="DIR")
    args = parser.parse_args()
    try:
        cfg = load(args.config)
    except Exception as exc:
        parser.error(f"configuration: {exc}")
    stop = Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    preview = args.preview or cfg["display"]["backend"] == "preview"
    engine = Engine(
        cfg, args.demo, encode if not (args.export or preview) else lambda x: x
    )
    try:
        if args.export:
            return export(engine, args.export)
        if preview:
            from .display.preview import Preview

            output = Preview(stop.set)
        else:
            from .display.framebuffer import Framebuffer

            output = Framebuffer(cfg["display"]["device"])
        try:
            run(engine, output, preview, stop)
        finally:
            output.close()
    finally:
        engine.close()


if __name__ == "__main__":
    main()
