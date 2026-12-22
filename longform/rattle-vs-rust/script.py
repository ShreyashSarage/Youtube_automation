"""Rattle vs Rust: Anthropic's new language that proves code correct, compared with Rust on the same bugs.
Every terminal output is real (captures/cap.json, rustc/cargo 1.97). Rattle code is shown, never run: it is copied
from Anthropic's official repo, github.com/anthropics/rattle (README.md and rattle/docs/GUIDE.md, released
Dec 17 2026 as a research preview). Facts used: README (goals, demos, security considerations, open questions,
acknowledgments) and GUIDE.md (contracts, proofs, operators need proofs, linear types, panics abort, what is missing).
Rust facts: the Rust Book ch. 3.2 (integer overflow: debug builds panic, release builds wrap) and ch. 9.1 (panic!)."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
CAP = json.load(open(os.path.join(HERE, "captures/cap.json")))
def out(k): return CAP[k]["out"].expandtabs(8)
def src(path): return open(os.path.join(HERE, "project", path)).read().expandtabs(4).rstrip("\n").split("\n")

STYLE = "clean"; MASCOT = True; THEME = "rattle"; VOICE = "bf_emma"; VOICE_SPEED = 1.05
PRONOUNCE = {"AnTT": "Ann T T", "MIR": "M I R", "x86": "x eighty six", "u8": "u eight", "usize": "u size", "LLVM": "L L V M",
             "zlib": "zee lib", "libdeflate": "lib deflate", "SIMD": "sim D", "Mathlib": "math lib", "QED": "Q E D", "rustc": "rust C"}
PROJECT = "rattle-vs-rust"
FIRST_CHAPTER = "Two programs, one bug"
PROMPT_DIR = {"home": "~", "proj": "~/rattle-vs-rust"}
TREE = ["src/", "src/lib.rs", "examples/", "examples/index.rs", "examples/overflow.rs",
        "rattle/", "rattle/max.rt", "rattle/vec.rt", "rattle/even.rt", "rattle/specs/", "rattle/specs/Lib.antt",
        "rattle/proofs/", "rattle/proofs/Lib.antt"]
TREE_INITIAL = TREE; TREE_LATER = {}
FILES = {f: src(f) for f in TREE if not f.endswith("/")}
def line_of(f, needle): return next(i + 1 for i, l in enumerate(FILES[f]) if needle in l)

DIAGRAMS = {
 "family": {"title": "Same family, different promise",
   "nodes": [{"id": "rust", "label": "Rust", "sub": "syntax · types · borrow checker · MIR", "x": 0, "y": 40, "w": 760, "h": 150, "color": "orange"},
             {"id": "rt", "label": "Rattle", "sub": "Rust-like · dependently typed", "x": 920, "y": 40, "w": 760, "h": 150, "color": "green"},
             {"id": "c", "label": "contracts", "sub": "requires · ensures", "x": 920, "y": 300, "w": 360, "h": 140, "color": "purple"},
             {"id": "p", "label": "proofs in AnTT", "sub": "checked at build time", "x": 1320, "y": 300, "w": 360, "h": 140, "color": "blue"}],
   "edges": [{"src": "rust", "dst": "rt", "label": "syntax, types, MIR, std follow Rust", "color": "gray"},
             {"src": "rt", "dst": "c", "color": "purple"}, {"src": "rt", "dst": "p", "color": "blue"}],
   "notes": [{"text": "Rust proves memory safety for safe code", "x": 380, "y": 560, "color": "orange", "size": 32},
             {"text": "Rattle can also prove the code does what it says", "x": 1300, "y": 560, "color": "green", "size": 32},
             {"text": "Anthropic · research preview · released Dec 17, 2026", "x": 840, "y": 700, "color": "gray", "size": 28}]},
 "build": {"title": "What a Rattle build does",
   "nodes": [{"id": "src", "label": "code + contracts", "sub": ".rt files", "x": 0, "y": 120, "w": 380, "h": 140, "color": "gray"},
             {"id": "mir", "label": "MIR", "sub": "formal semantics", "x": 430, "y": 120, "w": 380, "h": 140, "color": "blue"},
             {"id": "goals", "label": "goals", "sub": "facts you must prove", "x": 860, "y": 120, "w": 380, "h": 140, "color": "purple"},
             {"id": "ok", "label": "binary", "sub": "every proof checks", "x": 1300, "y": 20, "w": 380, "h": 140, "color": "green"},
             {"id": "no", "label": "build fails", "sub": "any goal is open", "x": 1300, "y": 240, "w": 380, "h": 140, "color": "red"}],
   "edges": [{"src": "src", "dst": "mir", "color": "gray"}, {"src": "mir", "dst": "goals", "color": "blue"},
             {"src": "goals", "dst": "ok", "label": "AnTT ✓", "color": "green"}, {"src": "goals", "dst": "no", "label": "✗", "color": "red"}],
   "notes": [{"text": "a passing build prints nothing about its proofs, except any axioms", "x": 840, "y": 540, "color": "gray", "size": 30},
             {"text": "the Rust dialect (a .rs file) proves safety with no proofs to write", "x": 840, "y": 630, "color": "orange", "size": 30}]},
 "ops": {"title": "In Rattle, every risky operator has a price",
   "nodes": [{"id": "a", "label": "a + b · a * b", "sub": "prove: no overflow", "x": 0, "y": 30, "w": 800, "h": 130, "color": "orange"},
             {"id": "b", "label": "a / b", "sub": "prove: b isn't zero", "x": 880, "y": 30, "w": 800, "h": 130, "color": "orange"},
             {"id": "c", "label": "a[i]", "sub": "prove: i is in bounds", "x": 0, "y": 210, "w": 800, "h": 130, "color": "blue"},
             {"id": "d", "label": "n as u8", "sub": "prove: the number fits", "x": 880, "y": 210, "w": 800, "h": 130, "color": "blue"},
             {"id": "e", "label": "float maths", "sub": "prove: the result isn't NaN", "x": 0, "y": 390, "w": 800, "h": 130, "color": "purple"},
             {"id": "f", "label": "want wrapping?", "sub": "say so: wrapping_add", "x": 880, "y": 390, "w": 800, "h": 130, "color": "green"}],
   "edges": [],
   "notes": [{"text": "Rattle doesn't check these at run time: each one creates a proof obligation", "x": 840, "y": 680, "color": "gray", "size": 30}]},
 "kinds": {"title": "What happens to a value you never use?",
   "nodes": [{"id": "lin", "label": "Linear (default)", "sub": "must be used exactly once: error", "x": 0, "y": 60, "w": 520, "h": 150, "color": "red"},
             {"id": "drop", "label": "#[derive(Drop)]", "sub": "dropped, like most Rust types", "x": 580, "y": 60, "w": 520, "h": 150, "color": "green"},
             {"id": "copy", "label": "Copy", "sub": "copied freely, no destructor", "x": 1160, "y": 60, "w": 520, "h": 150, "color": "blue"}],
   "edges": [],
   "notes": [{"text": "Rust: most types are affine, so an unused value is simply dropped", "x": 840, "y": 380, "color": "orange", "size": 32},
             {"text": "Rattle also has no unwinding: a panic aborts the process", "x": 840, "y": 470, "color": "gray", "size": 30}]},
 "deep": {"title": "How deep does the proof go?",
   "nodes": [{"id": "s", "label": "Rattle source → MIR", "sub": "trusted: the surface language has no formal semantics yet", "x": 140, "y": 0, "w": 1400, "h": 120, "color": "red"},
             {"id": "m", "label": "MIR + your proofs", "sub": "proved: contracts become goals, checked in AnTT", "x": 140, "y": 160, "w": 1400, "h": 120, "color": "green"},
             {"id": "b", "label": "verified backends, up to O3", "sub": "proved: each one preserves the program's meaning", "x": 140, "y": 320, "w": 1400, "h": 120, "color": "green"},
             {"id": "x", "label": "x86 executable bytes", "sub": "proved: the theorem is about the bytes Linux runs", "x": 140, "y": 480, "w": 1400, "h": 120, "color": "green"},
             {"id": "hw", "label": "model of x86 + Linux", "sub": "tested, not proved: no CPU or kernel bugs assumed", "x": 140, "y": 640, "w": 1400, "h": 120, "color": "red"}],
   "edges": [], "notes": []},
 "demos": {"title": "What Anthropic built with it",
   "nodes": [{"id": "z", "label": "verified zlib", "sub": "~1.5x libdeflate (preliminary)", "x": 0, "y": 30, "w": 800, "h": 140, "color": "green"},
             {"id": "r", "label": "verified ray tracer", "sub": "physics → floats, SIMD, threads", "x": 880, "y": 30, "w": 800, "h": 140, "color": "orange"},
             {"id": "c", "label": "verified compiler", "sub": "a one-line theorem", "x": 0, "y": 230, "w": 800, "h": 140, "color": "blue"},
             {"id": "m", "label": "Mathlib in AnTT", "sub": "230,000+ theorems checked", "x": 880, "y": 230, "w": 800, "h": 140, "color": "purple"},
             {"id": "l", "label": "Linux boots on the x86 model", "sub": "reset to a shell on four processors", "x": 440, "y": 430, "w": 800, "h": 140, "color": "gray"}],
   "edges": [],
   "notes": [{"text": "all performance numbers are Anthropic's own, marked preliminary", "x": 840, "y": 690, "color": "gray", "size": 28}]},
 "switch": {"title": "Should you switch?",
   "nodes": [{"id": "a", "label": "Production code", "sub": "Rust. Rattle: don't, says Anthropic", "x": 0, "y": 40, "w": 800, "h": 150, "color": "orange"},
             {"id": "b", "label": "Learning verification", "sub": "Rattle is a great playground", "x": 880, "y": 40, "w": 800, "h": 150, "color": "green"},
             {"id": "c", "label": "Cross-platform", "sub": "Rust. Rattle: x86-64 Linux only", "x": 0, "y": 270, "w": 800, "h": 150, "color": "blue"},
             {"id": "d", "label": "Packages", "sub": "Rust has crates.io · Rattle: no registry", "x": 880, "y": 270, "w": 800, "h": 150, "color": "purple"}],
   "edges": [],
   "notes": [{"text": "research preview · not maintained · not security audited · known holes", "x": 840, "y": 560, "color": "red", "size": 30},
             {"text": "everything you learn in Rust carries straight over", "x": 840, "y": 650, "color": "gray", "size": 30}]},
 "riddle": {"title": "Every proof checks. Can it still be wrong?",
   "nodes": [{"id": "a", "label": "1 · The spec is wrong", "sub": "you proved the wrong promise", "x": 0, "y": 60, "w": 520, "h": 160, "color": "orange"},
             {"id": "b", "label": "2 · Trusted edges", "sub": "frontend · C calls taken on trust", "x": 580, "y": 60, "w": 520, "h": 160, "color": "purple"},
             {"id": "c", "label": "3 · The machine", "sub": "a model, tested not proved", "x": 1160, "y": 60, "w": 520, "h": 160, "color": "blue"}],
   "edges": [],
   "notes": [{"text": "Yes. A proof is only as good as what it's about.", "x": 840, "y": 400, "color": "green", "size": 40},
             {"text": "That's why Rattle ships a threat model that lists its own holes.", "x": 840, "y": 500, "color": "gray", "size": 30}]},
}

def T(cmd, out="", term=1, d="proj", speed=None, pause=0.6, **kw):
    return dict(kind="cmd", cmd=cmd, out=out, term=term, dir=d, speed=speed, pause=pause, **kw)
def C(k_, **kw): return T(CAP[k_]["cmd"], out(k_), **kw)

SHOTS = [
 dict(id="cold_open", scene="terminal", actions=[C("index", pause=1.5)],
   say="This Rust program has a bug. It asks a list of three numbers for item ninety nine, and it crashes, while it's running. Now imagine a language that looks almost exactly like Rust, where this program could never have been built at all. That language is real. Anthropic released it five days ago. And at the end, I'll ask you one question that most people get wrong."),
 dict(id="intro", scene="title", title="Rattle vs Rust", subtitle="Anthropic's new language that proves your code correct", chips=["research preview", "Rust-like", "proofs", "x86-64 Linux"],
   say="It's called Rattle. Anthropic put it on GitHub on December seventeenth, as a research preview. Its goal is bold: prove that a program does what it promises, all the way down to the machine code bytes. Let's compare it with Rust on the exact same bugs."),
 dict(id="family", scene="diagram", diagram="family", chapter="Same family, different promise",
   say="First, how related are they? Very. Anthropic's README says Rattle's syntax, type system, MIR, which is the compiler's middle layer, and standard library all follow Rust's. The difference is one extra idea: a contract. A function can say what it requires, and what it ensures. Those are written in AnTT, Anthropic's proof assistant, and the build fails unless every proof checks."),

 dict(id="rust_max", scene="editor", file="src/lib.rs", show=True, highlight=[2, 3, 4], chapter="Rust: trust the tests",
   say="Let's start small. Here's max in Rust. If x is less than y, return y, otherwise x. And under it, a test with three examples."),
 dict(id="rust_test", scene="terminal", actions=[T("clear", pause=0.2), C("test", pause=1.5)],
   say="cargo test. One test, passed. Rust's compiler checked the types and the borrows, and our test checked three examples. But three examples aren't every input. The claim, max returns the larger number, lives only in our heads and our tests."),

 dict(id="rt_max", scene="editor", file="rattle/max.rt", show=True, highlight=[line_of("rattle/max.rt", "ensures"), line_of("rattle/max.rt", "#[total]")], chapter="Rattle: prove it",
   say="Here's the same function in Rattle, straight from Anthropic's guide. The body is identical. Two new things. Total means it never panics and always terminates. And ensures says: the result equals the larger of x and y. That's not a test. It's a promise about every possible input."),
 dict(id="rt_spec", scene="editor", file="rattle/specs/Lib.antt", show=True, highlight=[line_of("rattle/specs/Lib.antt", "abbrev"), line_of("rattle/specs/Lib.antt", "larger x y")],
   say="Larger is defined in the crate's specs folder, in AnTT. It takes two natural numbers and returns one. Notice the contract works with mathematical numbers, not machine integers."),
 dict(id="rt_proof", scene="editor", file="rattle/proofs/Lib.antt", show=True, highlight=[line_of("rattle/proofs/Lib.antt", "elim"), line_of("rattle/proofs/Lib.antt", "grind_qf")],
   say="And this is the proof. The compiler turns the contract into goals, facts you must prove. Here there's one: the return value is the larger one. The proof splits on which way the if went, and a tactic called grind finishes each branch. Writing this is the price. And Anthropic's bet is that AI models will increasingly help pay it."),
 dict(id="build", scene="diagram", diagram="build",
   say="So a Rattle build does this. Your code and contracts become MIR, which has fully defined formal semantics. The contracts become proof goals. If every goal checks, you get a binary. If one is open, the build fails. And if you just want to start, there's a Rust dialect: a plain dot R S file is proved memory safe with no proofs to write."),

 dict(id="idx_code", scene="editor", file="examples/index.rs", show=True, highlight=[3, 4, 5], chapter="Bug 1 · Index 99",
   say="Back to our crash. Three numbers, and an index computed at run time: three plus ninety six, ninety nine."),
 dict(id="idx_run", scene="terminal", actions=[T("clear", pause=0.2), C("index", pause=1.5)],
   say="Rust compiles it without complaint, and checks the index while the program runs. Index out of bounds: the length is three, but the index is ninety nine. That's a safe crash. No memory gets corrupted. But it's still a crash, and your users see it."),
 dict(id="rt_vec", scene="editor", file="rattle/vec.rt", show=True, highlight=[line_of("rattle/vec.rt", "requires")],
   say="Now look at Rattle's own vector accessor, from the README. There's no bounds check in the body at all. Instead: requires, index less than length. Every caller has to prove that before the program builds. Index ninety nine on a three item list can't be proved. So there's no binary, and no crash. And the code that does build pays nothing for a check at run time."),

 dict(id="ovf_code", scene="editor", file="examples/overflow.rs", show=True, highlight=[2, 3, 7], chapter="Bug 2 · 200 + 100",
   say="Bug number two is sneakier. A u8 holds zero to two hundred fifty five. So what's two hundred plus one hundred?"),
 dict(id="ovf_run", scene="terminal", actions=[T("clear", pause=0.2), C("overflow_dbg", pause=1.2), C("overflow_rel", pause=1.8)],
   say="In a debug build, Rust panics: attempt to add with overflow. Good.",
   say2="Now the release build. Two hundred plus one hundred equals forty four. No error. It silently wrapped around. That's documented Rust behaviour: release builds wrap unless you turn the check on. Your tests ran in debug, and they'd never see this."),
 dict(id="ops", scene="diagram", diagram="ops",
   say="Rattle closes that gap. It doesn't check operators at run time at all. Instead, every risky one creates a proof obligation. Plus and times: prove it doesn't overflow. Divide: prove you're not dividing by zero. An index: prove it's in bounds. A cast: prove it fits. Even float maths: prove you didn't make a not a number. And if you really want wrapping, you say so, with wrapping add."),

 dict(id="lin_code", scene="editor", file="rattle/even.rt", show=True, highlight=[line_of("rattle/even.rt", "ghost"), line_of("rattle/even.rt", "derive")], chapter="Values that won't vanish",
   say="Rattle changes ownership a little too. This struct, from the guide, carries a ghost field: a fact that only exists in proofs, here that n is even. Any code that builds an Even must prove it. Any code that holds one can rely on it."),
 dict(id="kinds", scene="diagram", diagram="kinds",
   say="And notice derive Drop. In Rattle, types are linear by default: a value must be used exactly once, and simply forgetting it is a compile error. Derive Drop, and you get Rust's usual behaviour back. One more difference: there's no unwinding. A panic kills the process straight away."),

 dict(id="deep", scene="diagram", diagram="deep", chapter="How deep does the proof go?",
   say="So how far down do the proofs go? Here Anthropic is refreshingly honest. Going from Rattle source to MIR is trusted, because the surface language has no formal semantics yet. From MIR down, it's proved: your proofs, then the verified backends, including an O3 optimizer Anthropic says is competitive with L L V M, down to the actual x86 bytes. And at the very bottom, the proofs end at a model of x86 and Linux. Its match with real hardware is tested, not proved."),
 dict(id="demos", scene="diagram", diagram="demos", chapter="What it can already do",
   say="And it isn't a toy. Anthropic shipped a verified zlib, which decompresses whole files about one and a half times as fast as libdeflate in their preliminary benchmark. A ray tracer proved from the physics down to floating point. A verified compiler. Nearly all of Lean's Mathlib, over two hundred thirty thousand theorems, checked in AnTT. And Linux boots on their formal model of an x86 machine."),
 dict(id="switch", scene="diagram", diagram="switch", chapter="Should you switch?",
   say="So should you switch from Rust? Not today, and Anthropic says so itself. It's a research preview. It isn't maintained, it isn't security audited, and it has known holes. It runs only on x86-64 Linux, and there's no package registry. But if you're curious about formal verification, it's a fantastic playground. And here's the good news: everything you learn in Rust carries straight over."),

 dict(id="riddle", scene="diagram", diagram="riddle", chapter="The riddle",
   say="Now, my question. A Rattle program builds. Every proof checks, all the way down to the bytes. Can it still do the wrong thing? Pause and decide.",
   say2="The answer is yes, in three ways. One: the spec can be wrong. You proved the code keeps a promise, but it was the wrong promise. Two: the edges are trusted, like the frontend, and calls into C. Three: the machine is a model. A CPU bug breaks the assumptions. That's why Rattle publishes a threat model listing its own holes. Which is more than most software tells you."),
 dict(id="outro", scene="title", title="Proofs, not just tests", subtitle="Rust catches bugs at run time · Rattle refuses to build them", outro=True,
   say="So, Rust checks at run time and trusts your tests. Rattle asks you to prove it, before there's a binary at all. Did you get the riddle right? Tell me in the comments. All the sources are in the description. Subscribe for daily Rust, and see you in the next one."),
]
