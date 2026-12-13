//! teleop: a ROS 2 node that sends 5 velocity commands to /cmd_vel.
use async_io::Timer;
use ros2_client::{Context, NodeName, NodeOptions};
use ros2_demo::{Twist, Vector3, cmd_vel_publisher};
use std::time::Duration;

fn main() {
    let context = Context::new().unwrap();
    let name = NodeName::new("/demo", "teleop").unwrap();
    let mut node = context.new_node(name, NodeOptions::new()).unwrap();
    let publisher = cmd_vel_publisher(&mut node);

    // The spinner does ROS 2 housekeeping (discovery) in the background.
    let executor = smol::Executor::new();
    executor.spawn(node.spinner().unwrap().spin()).detach();

    smol::block_on(executor.run(async {
        Timer::after(Duration::from_secs(2)).await; // let nodes meet
        for i in 1..=5 {
            let cmd = Twist {
                linear: Vector3 { x: 0.5, ..Default::default() },
                angular: Vector3 { z: 0.3, ..Default::default() },
            };
            publisher.async_publish(cmd).await.unwrap();
            println!("teleop: sent #{i}: forward 0.5 m/s, turn 0.3 rad/s");
            Timer::after(Duration::from_millis(500)).await;
        }
    }));
}
