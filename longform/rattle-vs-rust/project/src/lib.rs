/// Returns the larger of two numbers.
pub fn max(x: u8, y: u8) -> u8 {
    if x < y { y } else { x }
}

#[cfg(test)]
mod tests {
    use super::max;

    #[test]
    fn picks_the_larger_one() {
        assert_eq!(max(3, 7), 7);
        assert_eq!(max(9, 2), 9);
        assert_eq!(max(5, 5), 5);
    }
}
