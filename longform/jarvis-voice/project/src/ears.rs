use cpal::traits::{DeviceTrait, HostTrait, StreamTrait};
use std::error::Error;
use std::sync::{Arc, Mutex};
use whisper_rs::{
    FullParams, SamplingStrategy, WhisperContext, WhisperContextParameters,
};

/// Whisper wants mono audio at 16,000 samples per second.
const WHISPER_RATE: u32 = 16_000;

pub struct Ears {
    ctx: WhisperContext,
}

impl Ears {
    pub fn new(model: &str) -> Result<Self, Box<dyn Error>> {
        whisper_rs::install_logging_hooks(); // keep whisper.cpp quiet
        let params = WhisperContextParameters::default();
        let ctx = WhisperContext::new_with_params(model, params)?;
        Ok(Ears { ctx })
    }

    /// Speech -> text, fully offline.
    pub fn transcribe(&self, audio: &[f32]) -> Result<String, Box<dyn Error>> {
        let mut state = self.ctx.create_state()?;
        let greedy = SamplingStrategy::Greedy { best_of: 1 };
        let mut params = FullParams::new(greedy);
        params.set_language(Some("en"));
        params.set_print_progress(false);
        params.set_print_realtime(false);
        state.full(params, audio)?;
        let mut text = String::new();
        for segment in state.as_iter() {
            text.push_str(&segment.to_string());
        }
        Ok(text.trim().to_string())
    }
}

/// Record from the default microphone for `secs` seconds.
pub fn record_mic(secs: u64) -> Result<Vec<f32>, Box<dyn Error>> {
    let device = cpal::default_host()
        .default_input_device()
        .ok_or("no microphone found")?;
    let config = device.default_input_config()?;
    let (rate, channels) = (config.sample_rate(), config.channels() as usize);

    let buffer = Arc::new(Mutex::new(Vec::new()));
    let sink = Arc::clone(&buffer);
    let stream = device.build_input_stream(
        config.into(),
        move |data: &[f32], _: &_| sink.lock().unwrap().extend_from_slice(data),
        |err| eprintln!("mic error: {err}"),
        None,
    )?;
    stream.play()?;
    std::thread::sleep(std::time::Duration::from_secs(secs));
    drop(stream); // stop recording

    let samples = buffer.lock().unwrap().clone();
    Ok(to_whisper_format(&samples, channels, rate))
}

/// Load a recorded question from a WAV file.
pub fn load_wav(path: &str) -> Result<Vec<f32>, Box<dyn Error>> {
    let mut reader = hound::WavReader::open(path)?;
    let spec = reader.spec();
    let samples: Vec<f32> = reader
        .samples::<i16>()
        .map(|s| s.map(|v| v as f32 / i16::MAX as f32))
        .collect::<Result<_, _>>()?;
    Ok(to_whisper_format(&samples, spec.channels as usize, spec.sample_rate))
}

/// Mix down to mono, then resample to 16 kHz.
fn to_whisper_format(samples: &[f32], channels: usize, rate: u32) -> Vec<f32> {
    let mono: Vec<f32> = samples
        .chunks(channels)
        .map(|frame| frame.iter().sum::<f32>() / channels as f32)
        .collect();
    let step = rate as f32 / WHISPER_RATE as f32;
    let len = (mono.len() as f32 / step) as usize;
    (0..len).map(|i| mono[(i as f32 * step) as usize]).collect()
}
