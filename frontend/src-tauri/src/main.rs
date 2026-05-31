#![cfg_attr(
    all(not(debug_assertions), target_os = "windows"),
    windows_subsystem = "windows"
)]

use tauri::Manager;
use tauri::api::process::{Command, CommandEvent};

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            // Spawn the Python sidecar on app startup
            let sidecar_command = Command::new_sidecar("python_sidecar")
                .expect("failed to create sidecar command");

            let (mut _rx, _child) = sidecar_command.spawn()
                .expect("failed to spawn sidecar");

            // Store the child process handle so we can kill it on exit
            app.manage(_child);

            // Optionally log sidecar output
            tauri::async_runtime::spawn(async move {
                while let Some(event) = _rx.recv().await {
                    match event {
                        CommandEvent::Stdout(line) => println!("[sidecar] {}", line),
                        CommandEvent::Stderr(line) => eprintln!("[sidecar] {}", line),
                        CommandEvent::Error(err) => eprintln!("[sidecar error] {}", err),
                        CommandEvent::Terminated(status) => {
                            println!("[sidecar] exited with status: {:?}", status);
                            break;
                        }
                        _ => {}
                    }
                }
            });

            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
