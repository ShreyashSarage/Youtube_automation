mod brain;
mod ears;
mod mouth;

use std::error::Error;

const MODEL: &str = "models/ggml-base.en.bin";
const LISTEN_SECS: u64 = 5;

fn main() -> Result<(), Box<dyn Error>> {
    let wavs: Vec<String> = std::env::args().skip(1).collect();
    let ears = ears::Ears::new(MODEL)?;
    let mut brain = brain::Brain::new("qwen2.5:1.5b");
    println!("Jarvis is online. Say \"Jarvis\" to wake me up.");

    if wavs.is_empty() {
        // Live mode: listen to the microphone, one turn at a time.
        loop {
            println!("\n[mic] Listening for {LISTEN_SECS} seconds...");
            let audio = ears::record_mic(LISTEN_SECS)?;
            turn(&ears, &mut brain, &audio)?;
        }
    }
    // File mode: each argument is a recorded question (WAV).
    for path in &wavs {
        println!("\n> Playing {path}");
        turn(&ears, &mut brain, &ears::load_wav(path)?)?;
    }
    Ok(())
}

/// One conversation turn: hear -> understand -> answer -> speak.
fn turn(
    ears: &ears::Ears,
    brain: &mut brain::Brain,
    audio: &[f32],
) -> Result<(), Box<dyn Error>> {
    let heard = ears.transcribe(audio)?;
    println!("You said: {heard}");
    if !heard.to_lowercase().contains("jarvis") {
        println!("(no wake word, staying quiet)");
        return Ok(());
    }
    let reply = brain.ask(&heard)?;
    println!("Jarvis: {reply}");
    mouth::speak(&reply)?;
    Ok(())
}
