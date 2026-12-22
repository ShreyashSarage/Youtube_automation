// The same bug in every language: reading past the end.
fn main() {
    let v = vec![10, 20, 30];
    let i = v.len() + 96; // 99, computed at run time
    println!("v[{i}] = {}", v[i]);
}
