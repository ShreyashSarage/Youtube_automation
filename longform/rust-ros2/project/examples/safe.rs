//! The fix: Arc (a thread-safe Rc) and Mutex (a lock).
use std::sync::{Arc, Mutex};
use std::thread;

fn main() {
    let pose = Arc::new(Mutex::new(0.0_f64));
    let p = Arc::clone(&pose);
    let h = thread::spawn(move || *p.lock().unwrap() += 1.0);
    h.join().unwrap();
    println!("x = {}", pose.lock().unwrap());
}
