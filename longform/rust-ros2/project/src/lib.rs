//! Shared code for our two ROS 2 nodes: the message type, the
//! topic, and a tiny robot model.
use ros2_client::{
    Message, MessageTypeName, Name, Node, Publisher, QosProfile,
    Subscription,
    qos::{History, WhenFull},
};
use serde::{Deserialize, Serialize};

/// geometry_msgs/msg/Vector3: same fields, same order as the
/// .msg file, so the bytes match a C++ or Python node.
#[derive(Debug, Clone, Copy, Default, Serialize, Deserialize)]
pub struct Vector3 {
    pub x: f64,
    pub y: f64,
    pub z: f64,
}

/// geometry_msgs/msg/Twist: a velocity command.
#[derive(Debug, Clone, Copy, Default, Serialize, Deserialize)]
pub struct Twist {
    pub linear: Vector3,  // m/s
    pub angular: Vector3, // rad/s
}
impl Message for Twist {}

/// Send Twist messages on /cmd_vel ("drive the robot").
pub fn cmd_vel_publisher(node: &mut Node) -> Publisher<Twist> {
    let topic = node
        .create_topic(&cmd_vel_name(), twist_type(), &qos())
        .unwrap();
    node.create_publisher(&topic, None).unwrap()
}

/// Receive Twist messages from /cmd_vel.
pub fn cmd_vel_subscription(node: &mut Node) -> Subscription<Twist> {
    let topic = node
        .create_topic(&cmd_vel_name(), twist_type(), &qos())
        .unwrap();
    node.create_subscription(&topic, None).unwrap()
}

fn cmd_vel_name() -> Name {
    Name::new("/", "cmd_vel").unwrap()
}

fn twist_type() -> MessageTypeName {
    MessageTypeName::new("geometry_msgs", "Twist")
}

/// Reliable delivery, keep the last 10 messages.
fn qos() -> QosProfile {
    QosProfile::publisher_default()
        .reliability_reliable(WhenFull::DEFAULT)
        .history(History::KeepLast { depth: 10 })
}

/// Where the robot is: x, y in meters, theta in radians.
#[derive(Debug, Default, Clone, Copy, PartialEq)]
pub struct Pose {
    pub x: f64,
    pub y: f64,
    pub theta: f64,
}

impl Pose {
    /// Drive with `cmd` for `dt` seconds (a simple 2D robot).
    pub fn step(&mut self, cmd: &Twist, dt: f64) {
        self.theta += cmd.angular.z * dt;
        self.x += cmd.linear.x * self.theta.cos() * dt;
        self.y += cmd.linear.x * self.theta.sin() * dt;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn drives_straight_ahead() {
        let mut pose = Pose::default();
        let mut cmd = Twist::default();
        cmd.linear.x = 1.0;
        pose.step(&cmd, 2.0);
        assert_eq!(pose, Pose { x: 2.0, y: 0.0, theta: 0.0 });
    }
}
