use std::error::Error;
use std::process::Command;

/// Speak with the computer's built-in voice.
/// Set JARVIS_SAVE=dir to save each reply as a WAV instead of playing it.
pub fn speak(text: &str) -> Result<(), Box<dyn Error>> {
    let mut cmd = if cfg!(target_os = "macos") {
        let mut c = Command::new("say");
        c.arg(text);
        c
    } else if cfg!(target_os = "windows") {
        let script = format!(
            "Add-Type -AssemblyName System.Speech; \
             (New-Object System.Speech.Synthesis.SpeechSynthesizer)\
             .Speak('{}')",
            text.replace('\'', "''")
        );
        let mut c = Command::new("powershell");
        c.args(["-Command", &script]);
        c
    } else {
        let mut c = Command::new("espeak-ng");
        c.args(["-v", "en-gb-x-rp", "-s", "160", text]);
        if let Ok(dir) = std::env::var("JARVIS_SAVE") {
            let n = std::fs::read_dir(&dir)?.count() + 1;
            c.args(["-w", &format!("{dir}/reply{n}.wav")]);
        }
        c
    };
    cmd.status()?;
    Ok(())
}
