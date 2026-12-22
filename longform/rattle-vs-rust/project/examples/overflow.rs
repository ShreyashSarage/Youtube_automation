// A u8 holds 0..=255. What is 200 + 100?
fn add(a: u8, b: u8) -> u8 {
    a + b
}

fn main() {
    let total = add(200, std::hint::black_box(100));
    println!("200 + 100 = {total}");
}
