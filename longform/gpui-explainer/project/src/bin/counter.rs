// A click counter: state, a click handler, and a re-render
use gpui::{
    App, Application, Bounds, Context, Window, WindowBounds, WindowOptions,
    div, prelude::*, px, rgb, size,
};

struct Counter {
    count: i32,
}

impl Render for Counter {
    fn render(
        &mut self,
        _: &mut Window,
        cx: &mut Context<Self>,
    ) -> impl IntoElement {
        div()
            .flex()
            .flex_col()
            .gap_4()
            .size_full()
            .justify_center()
            .items_center()
            .bg(rgb(0x1e1e2e))
            .text_color(rgb(0xffffff))
            .text_3xl()
            .child(format!("Count: {}", self.count))
            .child(
                div()
                    .id("plus")
                    .px_4()
                    .py_2()
                    .rounded_md()
                    .bg(rgb(0xde6932))
                    .cursor_pointer()
                    .child("+1")
                    .on_click(cx.listener(|this, _, _, cx| {
                        this.count += 1;
                        cx.notify(); // state changed: render again
                    })),
            )
    }
}

fn main() {
    Application::new().run(|cx: &mut App| {
        let bounds = Bounds::centered(None, size(px(400.), px(300.)), cx);
        let options = WindowOptions {
            window_bounds: Some(WindowBounds::Windowed(bounds)),
            ..Default::default()
        };
        cx.open_window(options, |_, cx| cx.new(|_| Counter { count: 0 }))
            .unwrap();
        cx.activate(true);
    });
}
