"""Build Jarvis in Rust: an offline voice assistant (Whisper speech-to-text + a local Ollama model + the OS voice).
Every terminal output comes from captures/cap.json (a real run). The questions are clips made with a TTS voice (this
server has no microphone; said on screen); Jarvis's replies are the real espeak-ng WAVs the program saved in that run.
Clean style."""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
CAP = json.load(open(os.path.join(HERE, "captures/cap.json")))
def out(k): return CAP[k]["out"]
def src(path): return open(os.path.join(HERE, "project", path)).read().rstrip("\n").split("\n")

STYLE = "clean"
PRONOUNCE = {"qwen2.5:1.5b": "Qwen two point five, one point five B", "qwen2.5": "Qwen two point five", "Qwen": "Qwen",
             "cpal": "C pal", "whisper-rs": "whisper R S", "reqwest": "request", "serde_json": "sir day JSON", "serde": "sir day",
             "espeak-ng": "e speak N G", "WAV": "wave", "WAVs": "waves", "kHz": "kilohertz", "f32": "F thirty two",
             "ggml": "G G M L", "base.en": "base dot E N", "Arc": "arc", "Mutex": "mutex", "LLM": "L L M", "cfg!": "config"}
PROJECT = "jarvis"
FIRST_CHAPTER = "Jarvis, live"
PROMPT_DIR = {"home": "~", "proj": "~/jarvis"}
TREE = ["models/", "questions/", "src/", "src/brain.rs", "src/ears.rs", "src/main.rs", "src/mouth.rs", "Cargo.toml"]
TREE_INITIAL = ["src/", "src/main.rs", "Cargo.toml"]
FILES = {f"src/{n}": src(f"src/{n}") for n in ("main.rs", "ears.rs", "brain.rs", "mouth.rs")}
FILES["Cargo.toml"] = src("Cargo.toml")

# ---- the real run, split into turns: header, then one block per question
RUN = out("run").split("\n")
blocks, cur = [], []
for line in RUN:
    if line.startswith("> Playing") and cur: blocks.append(cur); cur = []
    cur.append(line)
blocks.append(cur)
def upto(n):  # run output through turn n (0 = only the header line)
    return "\n".join(l for b in blocks[: n + 1] for l in b).rstrip("\n")
def said(n): return next(l for l in blocks[n] if l.startswith("You said:")).split(": ", 1)[1]
def reply(n): return next(l for l in blocks[n] if l.startswith("Jarvis:")).split(": ", 1)[1]
def Q(n): return dict(file=f"audio/q{n}.wav", text=f"You: {said(n)}", gap=0.7)
def R(n, k): return dict(file=f"audio/reply{k}.wav", text=f"Jarvis: {reply(n)}", gap=0.9)
RUN_CMD = CAP["run"]["cmd"]

DIAGRAMS = {
 "plan": {"title": "How Jarvis works",
   "nodes": [{"id": "mic", "label": "Mic / WAV", "sub": "your voice", "x": 0, "y": 160, "w": 300, "h": 150, "color": "gray"},
             {"id": "ears", "label": "Ears", "sub": "Whisper: speech → text", "x": 360, "y": 160, "w": 380, "h": 150, "color": "blue"},
             {"id": "wake", "label": "\"jarvis\"?", "sub": "wake word check", "x": 800, "y": 160, "w": 300, "h": 150, "color": "purple"},
             {"id": "brain", "label": "Brain", "sub": "Ollama: local AI model", "x": 1160, "y": 160, "w": 400, "h": 150, "color": "orange"},
             {"id": "mouth", "label": "Mouth", "sub": "the OS voice speaks", "x": 1160, "y": 470, "w": 400, "h": 150, "color": "green"}],
   "edges": [{"src": "mic", "dst": "ears", "color": "gray"}, {"src": "ears", "dst": "wake", "color": "gray"},
             {"src": "wake", "dst": "brain", "label": "yes", "color": "gray"}, {"src": "brain", "dst": "mouth", "color": "gray"}],
   "notes": [{"text": "100% offline: no API keys, nothing leaves your computer", "x": 560, "y": 560, "color": "orange", "size": 32},
             {"text": "about 180 lines of Rust in 4 files", "x": 560, "y": 650, "color": "gray", "size": 28}]},
 "files": {"title": "Four files, one job each",
   "nodes": [{"id": "main", "label": "main.rs", "sub": "the loop: hear → think → speak", "mono": True, "x": 560, "y": 60, "w": 560, "h": 150, "color": "orange"},
             {"id": "ears", "label": "ears.rs", "sub": "mic, WAV files, Whisper", "mono": True, "x": 0, "y": 400, "w": 480, "h": 150, "color": "blue"},
             {"id": "brain", "label": "brain.rs", "sub": "talks to Ollama, remembers", "mono": True, "x": 600, "y": 400, "w": 480, "h": 150, "color": "purple"},
             {"id": "mouth", "label": "mouth.rs", "sub": "speaks with the OS voice", "mono": True, "x": 1200, "y": 400, "w": 480, "h": 150, "color": "green"}],
   "edges": [{"src": "main", "dst": "ears", "color": "gray"}, {"src": "main", "dst": "brain", "color": "gray"}, {"src": "main", "dst": "mouth", "color": "gray"}],
   "notes": [{"text": "Each file is a module: mod ears; mod brain; mod mouth;", "x": 840, "y": 700, "color": "gray", "size": 28}]},
 "audio": {"title": "What Whisper wants",
   "nodes": [{"id": "mic", "label": "your mic", "sub": "e.g. 48,000 samples/s · stereo", "x": 0, "y": 200, "w": 480, "h": 150, "color": "gray"},
             {"id": "mono", "label": "mono", "sub": "average left + right", "x": 600, "y": 200, "w": 400, "h": 150, "color": "blue"},
             {"id": "rate", "label": "16 kHz", "sub": "keep every 3rd sample", "x": 1120, "y": 200, "w": 420, "h": 150, "color": "orange"}],
   "edges": [{"src": "mic", "dst": "mono", "color": "gray"}, {"src": "mono", "dst": "rate", "color": "gray"}],
   "notes": [{"text": "Samples are f32 numbers between -1.0 and 1.0", "x": 780, "y": 520, "color": "gray", "size": 30},
             {"text": "Simple resampling is fine for speech. For music, use a proper resampler crate.", "x": 780, "y": 610, "color": "gray", "size": 26}]},
 "memory": {"title": "How Jarvis remembers",
   "nodes": [{"id": "sys", "label": "system", "sub": "You are Jarvis, calm and witty…", "x": 340, "y": 40, "w": 1000, "h": 110, "color": "purple"},
             {"id": "u1", "label": "user", "sub": "what's the capital of Japan?", "x": 340, "y": 180, "w": 1000, "h": 110, "color": "blue"},
             {"id": "a1", "label": "assistant", "sub": "Tokyo.", "x": 340, "y": 320, "w": 1000, "h": 110, "color": "orange"},
             {"id": "u2", "label": "user", "sub": "what was my first question?", "x": 340, "y": 460, "w": 1000, "h": 110, "color": "blue"}],
   "edges": [],
   "notes": [{"text": "Every request sends the WHOLE history. The model itself remembers nothing.", "x": 840, "y": 700, "color": "orange", "size": 30},
             {"text": "That's all \"memory\" is in a chat app: a Vec that keeps growing", "x": 840, "y": 780, "color": "gray", "size": 26}]},
 "next": {"title": "Make it yours",
   "nodes": [{"id": "v", "label": "Better voice", "sub": "a neural TTS like Piper", "x": 0, "y": 140, "w": 520, "h": 150, "color": "green"},
             {"id": "w", "label": "Real wake word", "sub": "listen all the time, wake on \"Jarvis\"", "x": 580, "y": 140, "w": 520, "h": 150, "color": "purple"},
             {"id": "t", "label": "Skills", "sub": "open apps, timers, weather", "x": 1160, "y": 140, "w": 520, "h": 150, "color": "orange"},
             {"id": "s", "label": "Stream replies", "sub": "\"stream\": true → speak sooner", "x": 290, "y": 400, "w": 520, "h": 150, "color": "blue"},
             {"id": "m", "label": "Bigger model", "sub": "qwen2.5:7b · llama3.2 · …", "x": 870, "y": 400, "w": 520, "h": 150, "color": "gray"}],
   "edges": [],
   "notes": [{"text": "One string in main.rs swaps the model", "x": 840, "y": 690, "color": "gray", "size": 28}]},
}

def T(cmd, out="", term=1, d="proj", speed=None, pause=0.6, **kw):
    return dict(kind="cmd", cmd=cmd, out=out, term=term, dir=d, speed=speed, pause=pause, **kw)
def C(k, **kw): return T(CAP[k]["cmd"], out(k), **kw)

SHOTS = [
 dict(id="cold", scene="terminal", actions=[T("clear", pause=0.2), T(RUN_CMD, upto(1), pause=1.0)], clips=[Q(1), R(1, 1)],
   say="This is Jarvis. | A voice assistant I built in Rust, in about a hundred and eighty lines. | It hears you, thinks with a local AI model, and talks back. Watch!"),
 dict(id="intro", scene="title", title="Build Jarvis in Rust", subtitle="An offline voice assistant: Whisper + Ollama + your computer's voice",
   chips=["Rust", "Whisper", "Ollama", "Voice AI"],
   say="No cloud. No API keys. Everything runs on your own machine. | Today we build it from scratch, step by step. | And you don't need any AI experience. Let's go!"),
 dict(id="plan", scene="diagram", diagram="plan", chapter="The plan",
   say="Here's the plan. Jarvis has three parts, just like a person. | Ears: Whisper, a speech recognition model, turns your voice into text. | Then a quick check: did you actually say Jarvis? If not, he stays quiet. | The brain: Ollama runs a small AI model, right on your computer. | And the mouth: your computer's built in voice reads the answer out loud."),
 dict(id="new", scene="terminal", chapter="Setup", actions=[T("clear", d="home", pause=0.2), C("new", d="home"), T("cd jarvis", d="home", pause=0.3), C("add", pause=1.0)],
   say="Let's start. cargo new jarvis. | Then six crates. Whisper R S, Rust bindings for whisper dot C P P. C pal, to read the microphone. Hound, for wave files. | Sir day and sir day JSON, to talk JSON. And request, to send HTTP requests to Ollama."),
 dict(id="model", scene="terminal", actions=[T("clear", pause=0.2), C("model", pause=1.2)],
   say="Next, the ears need a model. | This is Whisper base dot E N: English only, about a hundred and forty megabytes. | It's small enough to run fast on a normal C P U. Want better accuracy? Grab a bigger model from the same place."),
 dict(id="ollama", scene="terminal", actions=[T("clear", pause=0.2), C("pull", pause=0.6), C("try", pause=1.4)],
   say="Now the brain. Install Ollama from ollama dot com, then pull a model. | I'm using Qwen two point five, the one point five billion parameter version. About one gigabyte, and quick on a laptop. | Quick test, straight from the terminal. | It works. And it's all running locally!"),
 dict(id="api", scene="terminal", actions=[T("clear", pause=0.2), C("api", pause=1.6)],
   say="But we want Rust to talk to it, not the terminal. | Ollama runs a little web server on port eleven four three four. | Send it a list of messages as JSON, get a message back. | A role and some content. That's the whole API we need. Remember this shape: we'll build it in Rust in a minute."),
 dict(id="deps", scene="editor", file="Cargo.toml", show=True, highlight=[9],
   say="One quick look at Cargo dot toml. | Request comes with async and TLS turned on by default. But we only talk to localhost, and we want simple code. | So: default features false, and just two features. Blocking, for plain function calls without async. And JSON. | Smaller build, simpler code."),
 dict(id="files", scene="diagram", diagram="files", chapter="The code",
   say="Here's how the code is laid out. Four files, one job each. | Main runs the loop. Ears handles the mic, wave files and Whisper. Brain talks to Ollama. And mouth speaks. | Small files with one job each are much easier to read and to change later."),
 dict(id="main1", scene="editor", file="src/main.rs", type=(0, 14),
   say="Main dot R S. | First we declare our three modules. Then two constants: where the Whisper model lives, and how many seconds to listen. | In main, we collect the command line arguments. We load the ears, and create the brain with our model name."),
 dict(id="main2", scene="editor", file="src/main.rs", type=(14, 30),
   say="Two ways to run Jarvis. | No arguments? Live mode. Listen to the mic for five seconds, handle the turn, and loop forever. | Pass some wave files instead? He answers each recording in order. | That's handy for testing. And honestly? It's what I'll use in this video, because this server has no microphone."),
 dict(id="main3", scene="editor", file="src/main.rs", type=(30, 48),
   say="And here's one conversation turn. | Transcribe the audio, and print what we heard. | No Jarvis in the sentence? Stay quiet and return early. | Otherwise, ask the brain, print the reply, and speak it. | Hear, think, speak. That's the whole assistant!"),
 dict(id="ears1", scene="editor", file="src/ears.rs", type=(0, 21), chapter="Ears: Whisper",
   say="Now the ears. | Whisper wants audio at sixteen thousand samples per second. Remember that number. | Ears is a struct that holds the Whisper context: the loaded model. | We install logging hooks to keep whisper dot C P P quiet, then load the model once, at startup."),
 dict(id="ears2", scene="editor", file="src/ears.rs", type=(21, 38),
   say="Transcribe does the real work. | Create a state, pick greedy decoding, the fastest option. Set the language to English, and turn off the progress printing. | Then full runs the model on our audio. | Whisper hands back the text in segments, so we join them into one string."),
 dict(id="ears3", scene="editor", file="src/ears.rs", type=(38, 62),
   say="Recording the mic, with C pal. | Get the default host, the default input device, and its config. | C pal calls our closure on a separate audio thread, again and again, with fresh samples. | So we share a Vec between threads: an arc around a mutex. The callback locks it, and appends. | Sleep five seconds, drop the stream to stop recording, and grab the samples."),
 dict(id="ears4", scene="editor", file="src/ears.rs", type=(62, 84),
   say="Load wave does the same for a file: hound reads sixteen bit samples, and we scale them to floats between minus one and one. | Then both paths go through one helper, to whisper format."),
 dict(id="audio", scene="diagram", diagram="audio",
   say="Here's what it does. | Your mic might record forty eight thousand samples per second, in stereo. | First, average the channels into mono. | Then keep every third sample, to land on sixteen thousand. | It's simple, and it's good enough for speech."),
 dict(id="brain1", scene="editor", file="src/brain.rs", type=(0, 28), chapter="Brain: Ollama",
   say="Now the brain. | The Ollama address, and a persona: Jarvis is calm and witty, and answers in one or two short sentences. That matters for a voice assistant. Nobody wants a bulleted list read out loud! | A message struct, exactly the JSON shape we saw: role and content. Serde turns it into JSON and back. | Brain keeps the model name and the history, starting with the system message."),
 dict(id="brain2", scene="editor", file="src/brain.rs", type=(28, 49),
   say="Ask. | Push the question onto the history as a user message. | Build the JSON body with the JSON macro: the model, all the messages, and stream false, so we get one complete answer. | Post it with request, check the status, and parse the reply into our struct. | Then push the answer onto the history too."),
 dict(id="memory", scene="diagram", diagram="memory",
   say="Why keep the history? | Because the model remembers nothing between requests! | Every time, we send the whole conversation: the system message, your questions, and Jarvis's answers. | That's all memory is, in a chat app. A Vec that keeps growing."),
 dict(id="mouth", scene="editor", file="src/mouth.rs", type=(0, 32), chapter="Mouth: the voice",
   say="Last, the mouth. | Every operating system already has a voice. So we just call it with Command. | On a Mac, that's say. On Windows, PowerShell's speech synthesizer. On Linux, e speak N G, with a British voice, of course. | And for this video, a JARVIS save variable writes each reply to a wave file, so you can hear exactly what the program said."),
 dict(id="build", scene="terminal", chapter="Run it", actions=[T("clear", pause=0.2), C("build", pause=1.2)],
   say="Time to build. Release mode, because Whisper is a lot faster with optimizations on. | The first build compiles whisper dot C P P from source, so give it a minute."),
 dict(id="run1", scene="terminal", actions=[T("clear", pause=0.2), T(RUN_CMD, upto(1), pause=0.8)], clips=[Q(1), R(1, 1)],
   say="And now, the moment of truth. | I'm feeding Jarvis four recorded questions. They're voice clips I generated, since there's no microphone here. | On your machine, just run cargo run, and talk. | Question one."),
 dict(id="run2", scene="terminal", actions=[T("clear", pause=0.2), T(RUN_CMD, upto(2), pause=0.8)], clips=[Q(2)],
   say="Question two doesn't say Jarvis. Let's see if he ignores it."),
 dict(id="run2b", scene="terminal", actions=[T("clear", pause=0.2), T(RUN_CMD, upto(2), pause=0.8)],
   say="Perfect. He heard it, printed it, and stayed quiet. That's the wake word check doing its job."),
 dict(id="run3", scene="terminal", actions=[T("clear", pause=0.2), T(RUN_CMD, upto(3), pause=0.8)], clips=[Q(3), R(3, 2)],
   say="Question three. Something useful."),
 dict(id="run4", scene="terminal", actions=[T("clear", pause=0.2), T(RUN_CMD, upto(4), pause=0.8)], clips=[Q(4), R(4, 3)],
   say="Ownership! That's exactly what Rust Day seventeen covers. Good advice, Jarvis. | Now the real test. Does he remember my first question?"),
 dict(id="replies", scene="terminal", actions=[T("clear", pause=0.2), C("replies", pause=1.2)],
   say="He remembered! That's the history Vec at work. | And here are the three replies he spoke, saved as wave files. | The one we skipped? No wake word, so no reply. Exactly right."),
 dict(id="next", scene="diagram", diagram="next", chapter="Make it yours",
   say="So where do you go from here? | Want a nicer voice? Swap the mouth for a neural voice like Piper. | Make him listen all the time, and wake up on Jarvis. | Give him skills: open apps, set timers, check the weather. | Stream the reply, so he starts talking sooner. | Or try a bigger model. It's one string in main dot R S."),
 dict(id="outro", scene="title", title="Jarvis, in Rust", subtitle="Ears: Whisper  ·  Brain: Ollama  ·  Mouth: your OS voice", outro=True,
   say="And that's Jarvis! Ears, a brain and a mouth, in four small Rust files, running completely offline. | Your challenge: when you ask what time it is, answer from Rust directly, without asking the model. Done it? Drop it in the comments! | The full code is linked in the description. Subscribe for more Rust projects, and see you in the next one!"),
]
