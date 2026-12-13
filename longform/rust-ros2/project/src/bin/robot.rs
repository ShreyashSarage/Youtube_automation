//! robot: a ROS 2 node that listens on /cmd_vel and moves.
use futures::StreamExt;
use ros2_client::{Context, NodeName, NodeOptions};
use ros2_demo::{Pose, cmd_vel_subscription};
use std::pin::pin;

fn main() {
    let context = Context::new().unwrap();
    let name = NodeName::new("/demo", "robot").unwrap();
    let mut node = context.new_node(name, NodeOptions::new()).unwrap();
    let commands = cmd_vel_subscription(&mut node);

    let executor = smol::Executor::new();
    executor.spawn(node.spinner().unwrap().spin()).detach();
    println!("robot: waiting on /cmd_vel ...");

    let mut pose = Pose::default();
    smol::block_on(executor.run(async {
        // pin!: the stream must stay put in memory while we await it.
        let mut stream = pin!(commands.async_stream());
        for _ in 0..5 {
            // No callbacks: each message is just the next item.
            let Some(Ok((cmd, _info))) = stream.next().await else { break };
            pose.step(&cmd, 0.5); // commands come every 0.5 s
            println!(
                "robot: x={:.2} m  y={:.2} m  heading={:.2} rad",
                pose.x, pose.y, pose.theta
            );
        }
    }));
}
