//! Never asks whether the file was whole, so it must not compile.

use vintage::{Identity, Opener, decrypt};

fn main() {
    let identities = [Identity::Passphrase(b"word".to_vec())];
    let opener = Opener::new(&identities, 20);
    if let Ok((next, unfinished)) = opener.push(b"age") {
        println!("{}", unfinished.bytes.len());
    }
}
