use serde::{Deserialize, Serialize};
use std::error::Error;

const OLLAMA: &str = "http://localhost:11434/api/chat";
const PERSONA: &str = "You are Jarvis, a calm, witty voice assistant. \
    Answer in one or two short spoken sentences. No lists, no markdown.";

#[derive(Serialize, Deserialize, Clone)]
struct Message {
    role: String,
    content: String,
}

#[derive(Deserialize)]
struct ChatResponse {
    message: Message,
}

pub struct Brain {
    model: String,
    history: Vec<Message>, // the whole conversation, so Jarvis remembers
}

impl Brain {
    pub fn new(model: &str) -> Self {
        let system = Message { role: "system".into(), content: PERSONA.into() };
        Brain { model: model.into(), history: vec![system] }
    }

    pub fn ask(&mut self, question: &str) -> Result<String, Box<dyn Error>> {
        self.history.push(Message {
            role: "user".into(),
            content: question.into(),
        });
        let body = serde_json::json!({
            "model": self.model,
            "messages": self.history,
            "stream": false,
        });
        let res: ChatResponse = reqwest::blocking::Client::new()
            .post(OLLAMA)
            .json(&body)
            .send()?
            .error_for_status()?
            .json()?;
        self.history.push(res.message.clone());
        Ok(res.message.content.trim().to_string())
    }
}
