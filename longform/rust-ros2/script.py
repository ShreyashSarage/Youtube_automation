"""Rust + ROS 2: why Rust helps in robotics, the three ways to use it, and a real demo with two Rust ROS 2 nodes
talking over DDS (ros2-client 0.12.1, pure Rust, no ROS install). Every terminal output comes from captures/cap.json
(real run). Facts from the READMEs of ros2_rust (rclrs 0.8), r2r 0.9.7 and ros2-client 0.12.1. Clean style."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
CAP = json.load(open(os.path.join(HERE, "captures/cap.json")))
def out(k): return CAP[k]["out"]
def src(path): return open(os.path.join(HERE, "project", path)).read().rstrip("\n").split("\n")

STYLE = "clean"
PRONOUNCE = {"ROS": "Ross", "rclrs": "R C L R S", "rcl": "R C L", "rclcpp": "R C L C P P", "rclpy": "R C L pie",
             "r2r": "R two R", "serde": "sir dee", "smol": "small", "cmd_vel": "command vel", "QoS": "Q o S",
             "teleop": "tele op", "rmw": "R M W", "RustDDS": "Rust D D S", "colcon": "coal con"}
PROJECT = "ros2-demo"
FIRST_CHAPTER = "Rust meets ROS 2"
PROMPT_DIR = {"home": "~", "proj": "~/ros2-demo"}
TREE = ["src/", "src/bin/", "src/bin/robot.rs", "src/bin/teleop.rs", "src/lib.rs", "examples/", "examples/race.rs",
        "examples/safe.rs", "Cargo.toml"]
TREE_INITIAL = ["src/", "src/lib.rs", "Cargo.toml"]
TREE_LATER = {"src/bin/": "teleop", "src/bin/teleop.rs": "teleop", "src/bin/robot.rs": "teleop",
              "examples/": "race_code", "examples/race.rs": "race_code", "examples/safe.rs": "race_code"}
FILES = {f: src(f) for f in ("src/lib.rs", "src/bin/teleop.rs", "src/bin/robot.rs", "examples/race.rs", "examples/safe.rs")}
FILES["Cargo.toml"] = out("cargo_toml").split("\n")

DIAGRAMS = {
 "ros2": {"title": "ROS 2 in one picture",
   "nodes": [{"id": "cam", "label": "camera node", "sub": "C++", "x": 0, "y": 140, "w": 380, "h": 140, "color": "gray"},
             {"id": "plan", "label": "planner node", "sub": "Python", "x": 0, "y": 420, "w": 380, "h": 140, "color": "gray"},
             {"id": "topic", "label": "/cmd_vel", "sub": "a topic · typed messages", "mono": True, "x": 600, "y": 280, "w": 480, "h": 150, "color": "orange"},
             {"id": "motor", "label": "motor node", "sub": "Rust?", "x": 1300, "y": 280, "w": 380, "h": 150, "color": "green"}],
   "edges": [{"src": "cam", "dst": "topic", "color": "gray"}, {"src": "plan", "dst": "topic", "label": "publish", "color": "gray"},
             {"src": "topic", "dst": "motor", "label": "subscribe", "color": "gray"}],
   "notes": [{"text": "Nodes: small programs. Topics: named channels between them.", "x": 840, "y": 650, "color": "orange", "size": 30},
             {"text": "Under the hood: DDS, a standard network protocol. Any language can join.", "x": 840, "y": 730, "color": "gray", "size": 26}]},
 "why": {"title": "Why Rust for robots?",
   "nodes": [{"id": "mem", "label": "Memory safety", "sub": "no use-after-free · no dangling pointers", "x": 0, "y": 120, "w": 800, "h": 150, "color": "green"},
             {"id": "race", "label": "No data races", "sub": "checked at compile time (Send + Sync)", "x": 880, "y": 120, "w": 800, "h": 150, "color": "blue"},
             {"id": "gc", "label": "No garbage collector", "sub": "memory freed at a known point", "x": 0, "y": 360, "w": 800, "h": 150, "color": "orange"},
             {"id": "cargo", "label": "Cargo", "sub": "one tool: build · test · dependencies", "x": 880, "y": 360, "w": 800, "h": 150, "color": "purple"}],
   "edges": [],
   "notes": [{"text": "A crash on your laptop is a bug. A crash in a moving robot can break things.", "x": 840, "y": 640, "color": "orange", "size": 30},
             {"text": "Honest catch: most ROS packages are C++ and Python, and Rust support is younger", "x": 840, "y": 730, "color": "gray", "size": 26}]},
 "options": {"title": "Three ways to use Rust with ROS 2",
   "nodes": [{"id": "rclrs", "label": "rclrs", "sub": "ros2_rust · wraps ROS's C library (rcl)", "mono": False, "x": 0, "y": 120, "w": 540, "h": 170, "color": "orange"},
             {"id": "r2r", "label": "r2r", "sub": "async bindings · also wraps rcl", "mono": False, "x": 570, "y": 120, "w": 540, "h": 170, "color": "blue"},
             {"id": "rc", "label": "ros2-client", "sub": "pure Rust · its own DDS (RustDDS)", "mono": False, "x": 1140, "y": 120, "w": 540, "h": 170, "color": "green"},
             {"id": "n1", "label": "needs ROS 2 installed", "sub": "build with colcon or cargo", "x": 0, "y": 380, "w": 540, "h": 130, "color": "gray"},
             {"id": "n2", "label": "needs ROS 2 sourced", "sub": "then plain cargo build", "x": 570, "y": 380, "w": 540, "h": 130, "color": "gray"},
             {"id": "n3", "label": "no ROS install", "sub": "just cargo · talks DDS directly", "x": 1140, "y": 380, "w": 540, "h": 130, "color": "gray"}],
   "edges": [{"src": "rclrs", "dst": "n1", "color": "gray"}, {"src": "r2r", "dst": "n2", "color": "gray"}, {"src": "rc", "dst": "n3", "color": "gray"}],
   "notes": [{"text": "All three: topics, services, actions, parameters, async", "x": 840, "y": 640, "color": "orange", "size": 30},
             {"text": "All three are pre-1.0: expect API changes", "x": 840, "y": 720, "color": "gray", "size": 26}]},
 "plan": {"title": "Today's demo: two Rust nodes",
   "nodes": [{"id": "tele", "label": "teleop", "sub": "sends 5 drive commands", "x": 0, "y": 260, "w": 420, "h": 150, "color": "blue"},
             {"id": "topic", "label": "/cmd_vel", "sub": "geometry_msgs/Twist", "mono": True, "x": 620, "y": 260, "w": 440, "h": 150, "color": "orange"},
             {"id": "robot", "label": "robot", "sub": "moves · prints where it is", "x": 1260, "y": 260, "w": 420, "h": 150, "color": "green"}],
   "edges": [{"src": "tele", "dst": "topic", "label": "publish", "color": "gray"}, {"src": "topic", "dst": "robot", "label": "subscribe", "color": "gray"}],
   "notes": [{"text": "Twist = linear speed + angular speed: the standard ROS 'drive' message", "x": 840, "y": 560, "color": "orange", "size": 30},
             {"text": "Crate: ros2-client 0.12.1 · Jazzy by default · no ROS install on this machine", "x": 840, "y": 650, "color": "gray", "size": 26}]},
 "flow": {"title": "How one message travels",
   "nodes": [{"id": "t", "label": "Twist", "sub": "a Rust struct", "x": 0, "y": 220, "w": 300, "h": 140, "color": "blue"},
             {"id": "s", "label": "serde", "sub": "struct → bytes (CDR)", "x": 350, "y": 220, "w": 320, "h": 140, "color": "purple"},
             {"id": "d", "label": "DDS", "sub": "RTPS over UDP", "x": 720, "y": 220, "w": 300, "h": 140, "color": "orange"},
             {"id": "st", "label": "stream", "sub": "next().await", "mono": False, "x": 1070, "y": 220, "w": 280, "h": 140, "color": "green"},
             {"id": "p", "label": "Pose", "sub": "step()", "x": 1400, "y": 220, "w": 280, "h": 140, "color": "green"}],
   "edges": [{"src": "t", "dst": "s", "color": "gray"}, {"src": "s", "dst": "d", "color": "gray"},
             {"src": "d", "dst": "st", "color": "gray"}, {"src": "st", "dst": "p", "color": "gray"}],
   "notes": [{"text": "Discovery: nodes find each other on the network by themselves", "x": 840, "y": 500, "color": "orange", "size": 30},
             {"text": "Same type name + same field layout = a C++ or Python node can read it too", "x": 840, "y": 590, "color": "gray", "size": 26}]},
 "real": {"title": "Next: talk to real ROS 2 nodes",
   "nodes": [{"id": "rust", "label": "our Rust nodes", "sub": "ros2-client", "x": 0, "y": 200, "w": 480, "h": 150, "color": "green"},
             {"id": "dds", "label": "DDS network", "sub": "same domain · same machine or Wi-Fi", "x": 600, "y": 200, "w": 480, "h": 150, "color": "orange"},
             {"id": "ros", "label": "ROS 2 Jazzy", "sub": "ros2 topic echo /cmd_vel", "mono": False, "x": 1200, "y": 200, "w": 480, "h": 150, "color": "blue"}],
   "edges": [{"src": "rust", "dst": "dds", "color": "gray"}, {"src": "dds", "dst": "ros", "color": "gray"}],
   "notes": [{"text": "ros2-client says it works with rmw_fastrtps and rmw_cyclonedds", "x": 840, "y": 480, "color": "orange", "size": 30},
             {"text": "Not shown here: this recording machine has no ROS 2 installed", "x": 840, "y": 560, "color": "gray", "size": 26},
             {"text": "Need every ROS feature and package? Look at rclrs or r2r", "x": 840, "y": 640, "color": "gray", "size": 26}]},
}

def T(cmd, out="", term=1, d="proj", speed=None, pause=0.6, **kw):
    return dict(kind="cmd", cmd=cmd, out=out, term=term, dir=d, speed=speed, pause=pause, **kw)
def C(k, **kw): return T(CAP[k]["cmd"], out(k), **kw)

ADD = out("add").split("\n")
ADD_SHORT = "\n".join(ADD[:15])
ROBOT = out("robot").split("\n")

SHOTS = [
 dict(id="intro", scene="title", title="Rust + ROS 2", subtitle="Why Rust fits robotics, and two Rust nodes talking over DDS", chips=["Rust", "ROS 2", "Robotics", "DDS"],
   say="Robots run on ROS 2. And more and more people want to write those robots in Rust. | Why? And how do you actually do it? | Today: the why, the three ways to plug Rust into ROS 2, and a real demo. Two Rust nodes, driving a robot over the network. | Let's go!"),
 dict(id="ros2", scene="diagram", diagram="ros2",
   say="Quick refresher. What is ROS 2? | A robot isn't one big program. It's lots of small ones, called nodes. A camera node. A planner. A motor driver. | Nodes talk through topics: named channels with typed messages. One node publishes, others subscribe. | Under the hood that's DDS, a standard network protocol. So nodes can be written in C++, in Python, or in Rust, and still talk to each other."),
 dict(id="why", scene="diagram", diagram="why", chapter="Why Rust for robots?",
   say="So why Rust? Four reasons. | One: memory safety. Safe Rust has no use after free, and no dangling pointers. The compiler checks it. | Two: no data races. Robots are full of threads, and Rust checks thread safety at compile time. We'll see that live in a minute. | Three: no garbage collector. Memory is freed at a known point, so there's no collector pausing your control loop. | Four: Cargo. One tool to build, test, and manage dependencies. | Why does it matter? A crash on your laptop is a bug. A crash in a moving robot can break real things. | The honest catch: most ROS packages are C++ and Python, and Rust support is still younger."),
 dict(id="options", scene="diagram", diagram="options", chapter="3 ways to use Rust with ROS 2",
   say="Now, how do you plug Rust in? There are three main options. | rclrs, from the ros2 rust project. It wraps ROS's own C library, called rcl. You need ROS 2 installed, and you build with colcon or cargo. | r2r. Async bindings, also on top of rcl. Source your ROS install, then plain cargo build. | And ros2 client. This one is pure Rust. It brings its own DDS, called Rust DDS, so it doesn't need ROS installed at all. | All three do topics, services, actions and parameters. And all three are before version one, so expect API changes. | Today we use ros2 client, because this machine has no ROS install. Just cargo."),
 dict(id="plan", scene="diagram", diagram="plan", chapter="Demo: two Rust nodes",
   say="Here's the demo. | A teleop node sends five drive commands on the topic cmd_vel. | A robot node subscribes, moves, and prints where it is. | The message is geometry msgs Twist: a linear speed and an angular speed. It's the standard message for: drive the robot."),
 dict(id="new", scene="terminal", actions=[T("clear", d="home", pause=0.2), C("new", d="home"), T("cd ros2-demo", d="home", pause=0.3),
   T(CAP["add"]["cmd"], ADD_SHORT, speed=30, pause=1.2)],
   say="cargo new, as a library, because both nodes will share code. | Then cargo add: ros2 client, serde to turn structs into bytes, and smol plus futures for async. | Look at the features list. Humble and Jazzy are on, Jazzy is the default. You pick your ROS distro with a Cargo feature."),
 dict(id="tree", scene="terminal", actions=[T("clear", pause=0.2), C("tree", pause=0.8), C("rcl", pause=1.2)],
   say="Our direct dependencies: just five crates. | And here's a fun check. Search the whole dependency tree for rcl, rclcpp, Fast DDS or Cyclone. | Zero. No C ROS libraries at all. It's Rust all the way down."),
 dict(id="lib1", scene="editor", file="src/lib.rs", type=(0, 25), chapter="The message type",
   say="Now the code. First, the message. | In ROS, Twist is defined in a dot msg file: two Vector3s, each with x, y and z, as 64 bit floats. | We write the same thing as plain Rust structs, with serde's Serialize and Deserialize. | Same names, same field order, same types. So the bytes on the wire match a C++ or Python node. | One empty impl marks it as a ROS message."),
 dict(id="lib2", scene="editor", file="src/lib.rs", type=(25, 56),
   say="Next, the topic. | A publisher helper and a subscription helper, both on slash cmd_vel, with the type name geometry msgs Twist. | And QoS: quality of service. We ask for reliable delivery, and keep the last ten messages. | These helpers live in the library, so both nodes agree on the topic. One place, no typos."),
 dict(id="lib3", scene="editor", file="src/lib.rs", type=(56, 87),
   say="And a tiny robot model. A Pose: x, y, and a heading called theta. | step drives with a command for dt seconds. Turn by the angular speed, then move along the heading. | Plus a unit test. Drive straight at one meter per second for two seconds, and you should be at x equals two."),
 dict(id="test", scene="terminal", actions=[T("clear", pause=0.2), C("test", pause=1.2)],
   say="cargo test. | Our robot model works. And notice: no robot, no ROS, no network needed to test the logic. That's a nice side effect of keeping it in plain Rust."),
 dict(id="teleop", scene="editor", file="src/bin/teleop.rs", type=(0, 29), chapter="The two nodes",
   say="Node one: teleop. | Create a context and a node called teleop, in the slash demo namespace. Grab our publisher. | The spinner does ROS housekeeping in the background, like discovery. We run it on a small smol executor. | Then the async part. Wait two seconds so the nodes can find each other. Then send five commands: forward at half a meter per second, turning at point three radians per second, one every half second."),
 dict(id="robot", scene="editor", file="src/bin/robot.rs", type=(0, 31),
   say="Node two: the robot. Same setup, but with a subscription. | And here's the Rust twist. No callbacks! The subscription is an async stream. Each message is just the next item. | pin keeps the stream in one place in memory while we wait on it. | For each command, step the pose by half a second and print where we are."),
 dict(id="flow", scene="diagram", diagram="flow",
   say="So what happens to one message? | The Twist struct goes through serde and becomes bytes, in DDS's standard CDR format. | DDS sends it over UDP. The nodes found each other by themselves, no server needed. | On the other side, it pops out of the stream, and the pose moves."),
 dict(id="run", scene="split", chapter="Run it", actions=[
   T("clear", pause=0.2),
   T("cargo run -q --bin robot", ROBOT[0], term=2, pause=0.8),
   C("teleop", speed=1.6),
   dict(kind="reveal", term=2, text="\n".join(ROBOT[1:]), speed=0, sync_with_prev=True)],
   say="Moment of truth. On the right, the robot. It waits on cmd_vel. | On the left, teleop. | And there it goes! Every command arrives, and the robot moves: x, y, and the heading turning by point one five radians each step. | Two Rust programs, talking real ROS 2 DDS, with zero ROS installed."),
 dict(id="race_code", scene="editor", file="examples/race.rs", type=(0, 12), chapter="Rust's safety, for robots",
   say="Remember reason two, no data races? Let's see it. | A robot's pose, shared with a second thread that moves it. | We wrap it in Rc and RefCell, a common way to share data in single threaded Rust. Will it compile?"),
 dict(id="race", scene="terminal", actions=[T("clear", pause=0.2), C("race", pause=1.6)],
   say="Nope! Error E zero two seven seven. Rc can't be sent between threads safely. | Rc's counter isn't atomic. Two threads updating it at once could corrupt it. In C plus plus that's a bug you hunt at runtime, maybe on the robot. In Rust, it's a compile error."),
 dict(id="safe_code", scene="editor", file="examples/safe.rs", type=(0, 11),
   say="The fix: Arc, a thread safe Rc, and a Mutex, a lock. | Now only one thread can touch the pose at a time, and the compiler is happy."),
 dict(id="safe", scene="terminal", actions=[T("clear", pause=0.2), C("safe", pause=0.8), C("release", pause=1.2)],
   say="Run it: x equals one. Safe. | And a release build. Each node is one file, about five point seven megabytes. Copy it to your robot and run it."),
 dict(id="real", scene="diagram", diagram="real", chapter="Next steps",
   say="Where next? Talk to real ROS 2 nodes. | Our nodes speak DDS. ros2 client says it works with the two common ROS middlewares, Fast DDS and Cyclone. | So on a machine with ROS 2 Jazzy, you could run ros2 topic echo cmd_vel and watch our commands. I can't show that here, this machine has no ROS installed. | And if you need every ROS feature and package, look at rclrs or r2r."),
 dict(id="outro", scene="title", title="Rust + ROS 2", subtitle="Memory safe  ·  no data races  ·  no GC  ·  three ways in", outro=True,
   say="So that's Rust and ROS 2! Safety the compiler checks, no garbage collector, and three ways in: rclrs, r2r, and pure Rust ros2 client. | Your challenge: make the robot publish its pose on a second topic. Drop your code in the comments! | The code is in the description. Subscribe for more Rust, and see you in the next one!"),
]
