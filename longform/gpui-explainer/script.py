"""GPUI explained: Zed's GPU UI framework for Rust. Explainer (no build-along: the window can't be shown on a headless
server). Every terminal output comes from captures/cap.json (real run). Facts only from gpui 0.2.2's README, Cargo.toml,
source and its official hello_world example. Clean style."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
CAP = json.load(open(os.path.join(HERE, "captures/cap.json")))
def out(k): return CAP[k]["out"]
def src(path): return open(os.path.join(HERE, "project", path)).read().rstrip("\n").split("\n")

STYLE = "clean"
PRONOUNCE = {"xattr": "X attr", "libc": "lib C", "cx": "C X", "rgb": "R G B"}
PROJECT = "gpui-demo"
FIRST_CHAPTER = "What is GPUI?"
PROMPT_DIR = {"home": "~", "proj": "~/gpui-demo"}
TREE = ["src/", "src/bin/", "src/bin/counter.rs", "src/bin/hello.rs", "xattr-patched/", "Cargo.lock", "Cargo.toml"]
TREE_INITIAL = ["src/", "src/bin/", "src/bin/counter.rs", "src/bin/hello.rs", "xattr-patched/", "Cargo.lock", "Cargo.toml"]
FILES = {"src/bin/counter.rs": src("src/bin/counter.rs"), "src/bin/hello.rs": src("src/bin/hello.rs"),
         "Cargo.toml": out("patch").split("\n")}

DIAGRAMS = {
 "what": {"title": "GPUI in one picture",
   "nodes": [{"id": "zed", "label": "Zed", "sub": "the code editor", "x": 0, "y": 120, "w": 380, "h": 140, "color": "gray"},
             {"id": "gpui", "label": "GPUI", "sub": "Rust UI framework · Apache-2.0", "x": 520, "y": 120, "w": 520, "h": 140, "color": "orange"},
             {"id": "gpu", "label": "your GPU", "sub": "draws every frame", "x": 1180, "y": 120, "w": 420, "h": 140, "color": "green"},
             {"id": "h1", "label": "hybrid", "sub": "immediate + retained mode", "x": 120, "y": 430, "w": 420, "h": 130, "color": "blue"},
             {"id": "h2", "label": "macOS · Linux", "sub": "README · Windows code too", "x": 600, "y": 430, "w": 420, "h": 130, "color": "blue"},
             {"id": "h3", "label": "pre-1.0", "sub": "breaking changes happen", "x": 1080, "y": 430, "w": 420, "h": 130, "color": "purple"}],
   "edges": [{"src": "zed", "dst": "gpui", "label": "uses", "color": "gray"}, {"src": "gpui", "dst": "gpu", "label": "draws", "color": "gray"}],
   "notes": [{"text": "Made by the Zed team, for Zed, published on crates.io as gpui", "x": 800, "y": 700, "color": "orange", "size": 30}]},
 "registers": {"title": "Three ways to work with GPUI",
   "nodes": [{"id": "ent", "label": "Entities", "sub": "your state, owned by the App", "x": 0, "y": 160, "w": 460, "h": 170, "color": "blue"},
             {"id": "view", "label": "Views", "sub": "impl Render → div() tree", "mono": False, "x": 600, "y": 160, "w": 460, "h": 170, "color": "orange"},
             {"id": "el", "label": "Elements", "sub": "low level: custom layout + paint", "x": 1200, "y": 160, "w": 460, "h": 170, "color": "purple"}],
   "edges": [{"src": "ent", "dst": "view", "label": "renders", "color": "gray"},
             {"src": "view", "dst": "el", "label": "builds", "color": "gray"}],
   "notes": [{"text": "Most of your code: Entities + Views", "x": 830, "y": 480, "color": "orange", "size": 32},
             {"text": "Elements: when you need something div() can't do (Zed's editor text is one)", "x": 830, "y": 570, "color": "gray", "size": 26},
             {"text": "Plus: Actions for keyboard shortcuts · an async executor · #[gpui::test]", "x": 830, "y": 680, "color": "gray", "size": 26}]},
 "pipeline": {"title": "From state to pixels",
   "nodes": [{"id": "click", "label": "click", "sub": "on_click handler", "x": 0, "y": 200, "w": 280, "h": 140, "color": "gray"},
             {"id": "state", "label": "count += 1", "sub": "cx.notify()", "mono": True, "x": 340, "y": 200, "w": 300, "h": 140, "color": "blue"},
             {"id": "render", "label": "render()", "sub": "returns a new div() tree", "mono": True, "x": 700, "y": 200, "w": 320, "h": 140, "color": "orange"},
             {"id": "layout", "label": "layout", "sub": "taffy · flexbox", "x": 1080, "y": 200, "w": 280, "h": 140, "color": "purple"},
             {"id": "gpu", "label": "GPU", "sub": "Metal · Vulkan (blade)", "x": 1420, "y": 200, "w": 280, "h": 140, "color": "green"}],
   "edges": [{"src": "click", "dst": "state", "color": "gray"}, {"src": "state", "dst": "render", "color": "gray"},
             {"src": "render", "dst": "layout", "color": "gray"}, {"src": "layout", "dst": "gpu", "color": "gray"}],
   "notes": [{"text": "Immediate-mode feel: describe the whole UI again every time state changes", "x": 850, "y": 470, "color": "orange", "size": 30},
             {"text": "Retained part: GPUI keeps your state (entities) and element ids between frames", "x": 850, "y": 550, "color": "gray", "size": 26},
             {"text": "Text: cosmic-text on Linux · window: Wayland or X11", "x": 850, "y": 630, "color": "gray", "size": 26}]},
 "counter_ui": {"title": "What counter draws (illustration: no display on this server)",
   "nodes": [{"id": "win", "label": "Count: 0", "sub": "400 × 300 window · bg #1e1e2e · text_3xl", "x": 480, "y": 120, "w": 740, "h": 200, "color": "gray"},
             {"id": "btn", "label": "+1", "sub": "id(\"plus\") · bg #de6932 · rounded_md", "x": 640, "y": 400, "w": 420, "h": 150, "color": "orange"}],
   "edges": [{"src": "btn", "dst": "win", "label": "click → count + 1 → re-render", "color": "orange"}],
   "notes": [{"text": "flex_col + gap_4 + justify_center + items_center: stacked and centered", "x": 850, "y": 690, "color": "gray", "size": 28}]},
 "why_fail": {"title": "Why the Linux build failed",
   "nodes": [{"id": "gpui", "label": "gpui 0.2.2", "x": 0, "y": 180, "w": 320, "h": 120, "color": "orange"},
             {"id": "x", "label": "xattr 0.2.3", "sub": "uses libc::ENOATTR", "mono": False, "x": 440, "y": 180, "w": 380, "h": 120, "color": "blue"},
             {"id": "libc", "label": "libc 0.2.191", "sub": "ENOATTR is gone on Linux", "x": 940, "y": 180, "w": 420, "h": 120, "color": "purple"},
             {"id": "fix", "label": "local patch", "sub": "ENOATTR → ENODATA", "mono": False, "x": 520, "y": 470, "w": 520, "h": 130, "color": "green"}],
   "edges": [{"src": "gpui", "dst": "x", "label": "deep dep", "color": "gray"}, {"src": "x", "dst": "libc", "label": "uses", "color": "gray"},
             {"src": "fix", "dst": "x", "label": "[patch.crates-io]", "color": "green"}],
   "notes": [{"text": "On Linux, ENOATTR was always just another name for ENODATA: same error number", "x": 800, "y": 720, "color": "gray", "size": 26},
             {"text": "macOS isn't affected · a newer gpui release may fix this for you", "x": 800, "y": 790, "color": "orange", "size": 26}]},
 "when": {"title": "Should you use GPUI?",
   "nodes": [{"id": "yes", "label": "Good fit", "sub": "fast desktop apps · you like Rust all the way down", "x": 0, "y": 160, "w": 780, "h": 150, "color": "green"},
             {"id": "no", "label": "Think twice", "sub": "need the web · need stable APIs today", "x": 880, "y": 160, "w": 780, "h": 150, "color": "purple"},
             {"id": "learn", "label": "How to learn it", "sub": "the examples · then read Zed's source", "x": 440, "y": 430, "w": 780, "h": 150, "color": "orange"}],
   "edges": [],
   "notes": [{"text": "The README itself says: the best way to learn GPUI is to read the Zed source code", "x": 830, "y": 700, "color": "gray", "size": 28}]},
}

def T(cmd, out="", term=1, d="proj", speed=None, pause=0.6, **kw):
    return dict(kind="cmd", cmd=cmd, out=out, term=term, dir=d, speed=speed, pause=pause, **kw)
def C(k, **kw): return T(CAP[k]["cmd"], out(k), **kw)

SHOTS = [
 dict(id="intro", scene="title", title="GPUI explained", subtitle="The GPU-powered Rust UI framework behind the Zed editor", chips=["Rust", "GPUI", "Zed", "GUI"],
   say="Zed is one of the fastest code editors out there. | And every single pixel? Drawn by a Rust framework called GPUI. | Today we crack it open: how it works, real code, and a nasty Linux build error, fixed in one line. | Let's go!"),
 dict(id="what", scene="diagram", diagram="what",
   say="So what is GPUI? | It's the UI framework the Zed team built for Zed itself. And it's on crates dot io, so you can use it too. | Everything is drawn on your GPU. Every frame. | It's a hybrid of immediate mode and retained mode. More on that in a second. | The README lists macOS and Linux, and there's Windows code in the crate too. | One heads up: it's pre version one. Expect breaking changes!"),
 dict(id="registers", scene="diagram", diagram="registers", chapter="The three registers",
   say="GPUI gives you three levels to work at. | Level one: entities. That's your state, owned by the app. | Level two: views. A view is an entity that implements Render, and builds its UI with div. Know Tailwind CSS? Then you'll feel right at home. | Level three: elements. The low level stuff, custom layout and painting, for when div isn't enough. | Most of your code? Entities and views. Plus you get actions for keyboard shortcuts, an async executor, and a test macro."),
 dict(id="pipeline", scene="diagram", diagram="pipeline",
   say="So how does a frame actually happen? Let's follow one click! | Click. Your state changes. You call notify. | GPUI runs your render function again, and you hand back a fresh tree of divs. | Taffy, a flexbox engine, does the layout. Then the GPU draws it: Metal on macOS, Vulkan through blade on Linux. | That's the immediate mode part: describe the whole UI from your state, every time. The retained part? GPUI keeps your entities and element IDs between frames."),
 dict(id="new", scene="terminal", chapter="Setup on Linux", actions=[T("clear", d="home", pause=0.2), C("new", d="home"), T("cd gpui-demo", d="home", pause=0.3), T(CAP["add"]["cmd"], "\n".join(out("add").split("\n")[-6:]), speed=30, pause=1.0)],
   say="Enough theory. Let's build! | cargo new, cargo add gpui. | Whoa, look at that: one line, over seven hundred crates. Grab a coffee: a release build took almost five minutes here."),
 dict(id="build_fail", scene="terminal", actions=[T("clear", pause=0.2), C("build_fail", pause=1.5)],
   say="And boom. On Linux, the very first build fails! | The error is in a crate called xattr. It can't find ENOATTR in libc. | Good news though: it's not your code, and it's not GPUI's code either."),
 dict(id="tree", scene="terminal", actions=[T("clear", pause=0.2), C("tree", pause=1.2)],
   say="So who even pulls in xattr? cargo tree dash i will tell us. | GPUI's HTTP client uses Zed's async tar crate, and that one needs xattr. | It's buried deep in GPUI's dependencies. We can't just delete it."),
 dict(id="why_fail", scene="diagram", diagram="why_fail",
   say="Here's the story. | xattr zero point two point three uses ENOATTR from libc. | The newest libc removed that name on Linux. But on Linux, it was always just another name for ENODATA. Same error number! | So the fix is tiny. On a Mac? You won't even see this. And a newer GPUI release may fix it for you."),
 dict(id="fix", scene="terminal", chapter="The fix", actions=[T("clear", pause=0.2), C("copy"), C("sed"), C("patch", pause=1.5)],
   say="The fix, in three quick steps. | One: copy xattr's source into the project. | Two: swap that one constant with sed. | Three: add a patch section to Cargo dot toml, pointing at our copy. | Cargo's patch feature swaps a crate everywhere in your dependency tree. No forking, no waiting for anyone."),
 dict(id="build_ok", scene="terminal", actions=[T("clear", pause=0.2), C("build_ok", pause=0.8), C("bins", pause=1.2)],
   say="Now two programs in source bin: the official hello world, and a little counter. | Build again, and... it works! | But wait. Almost five hundred megabytes each?! | Relax. That's a debug build, stuffed with debug info for hundreds of crates."),
 dict(id="release", scene="terminal", actions=[T("clear", pause=0.2), C("release", pause=0.6), C("rbins", pause=1.2)],
   say="Switch to release mode, and boom: about twenty four megabytes each. A complete, GPU accelerated app! | So when you ship, always ship a release build."),
 dict(id="hello1", scene="editor", file="src/bin/hello.rs", type=(0, 16), chapter="Hello world, line by line",
   say="Let's read the official hello world. | A struct holds the state: just a SharedString, a string that's cheap to clone. | Implement Render, and it becomes a view. | render gets the window and a context, and returns anything that can become an element."),
 dict(id="hello2", scene="editor", file="src/bin/hello.rs", type=(16, 30),
   say="And here's the fun part: the style API. | div, flex, flex column, a gap, a background, a size, centered content, a shadow, a blue border. Then text size and color. | If you've touched Tailwind, this looks almost identical, right? | And child adds the text: Hello, World!"),
 dict(id="hello3", scene="editor", file="src/bin/hello.rs", type=(30, 52),
   say="Next, a row of little squares. Each one is a div with a size, a color, a dashed border, and rounded corners. | The example copies this six times. It's just Rust, so in your code, use a loop or a helper."),
 dict(id="hello4", scene="editor", file="src/bin/hello.rs", type=(93, 111),
   say='And main. We create an application and run it. | Inside, we center a five hundred by five hundred window on the screen, open it with our view as the root, and activate the app, so the window comes to the front.'),
 dict(id="counter1", scene="editor", file="src/bin/counter.rs", type=(6, 27), chapter="Interactivity: a counter",
   say="Now let's make something you can click! | The state? One number. | render builds a centered column showing the count, with the same style methods you just saw."),
 dict(id="counter2", scene="editor", file="src/bin/counter.rs", type=(27, 41),
   say="Here's the button: a div with an ID. | Why the ID? GPUI uses it to track this element between frames. And only elements with an ID get on click! | cx dot listener gives the handler access to our counter. Add one, then call notify. | Notify says: state changed, render again! Forget it, and your number just sits there."),
 dict(id="counter_ui", scene="diagram", diagram="counter_ui",
   say="Here's what the counter draws. This is an illustration, because the real window needs a display. | A dark four hundred by three hundred window. The count, big and white. And an orange plus one button below."),
 dict(id="run", scene="terminal", chapter="Running it", actions=[T("clear", pause=0.2), C("run", pause=1.5)],
   say="Now, full honesty time. | This video was recorded on a cloud server with no screen. So when I run the counter, GPUI finds no Wayland or X11 display, and the window can't open. | On your Mac or Linux desktop? Same command, and the window pops right up."),
 dict(id="when", scene="diagram", diagram="when", chapter="Should you use it?",
   say="So, should you use GPUI? | Want a fast, native desktop app, with Rust all the way down? Great fit! And Zed proves it scales to a big, real app. | Need the web, or APIs that never change under you? Think twice. | Want to learn it? Even the README says: start with the examples, then read Zed's source code."),
 dict(id="outro", scene="title", title="GPUI: Rust UI on the GPU", subtitle="Entities  ·  Views  ·  Elements  ·  render → taffy → GPU", outro=True,
   say="And that's GPUI! Entities for state, views with a Tailwind style API, elements for the low level, all drawn on the GPU. | Your challenge: add a minus one button to the counter. Done it? Drop it in the comments! | Code and the Linux fix are in the description. Subscribe for more Rust, and see you in the next one!"),
]
