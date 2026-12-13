//! A shared pose, changed from another thread. Does it compile?
use std::cell::RefCell;
use std::rc::Rc;
use std::thread;

fn main() {
    let pose = Rc::new(RefCell::new(0.0_f64));
    let p = pose.clone();
    let h = thread::spawn(move || *p.borrow_mut() += 1.0);
    h.join().unwrap();
    println!("x = {}", pose.borrow());
}
