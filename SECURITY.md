# Security

## What counts

vintage protects files, and opens files that were damaged or made by others. A report is wanted for:

- a file that is taken for whole though it was changed or cut, or content that comes out and isn't the beginning of what was encrypted;
- a file that this program made and that doesn't open with its key or passphrase;
- a key, a nonce or a random value that is used for two things, or a secret that gets into a message, an argument, a file or a core file;
- an output that has its name before all of it was checked, or an old file that is lost though the new one was refused;
- a file that is read and lost by the same call, such as a file of keys;
- a file that somebody can read or write who could not do so with the old file under that name;
- a status or a message that says more than is true: 0 for something that isn't whole, or "cut" for a wrong key;
- a file that makes the library panic, or that costs more than the limits allow;
- a text from a file that changes what the terminal shows of the rest;
- a definition in a `specs/` folder that isn't what its standard or the description of the format says;
- a theorem that is stated so that it is empty, or proved from an axiom, or a build rule that turns proofs off without saying so.

Not a vulnerability, since [the list of promises](docs/guarantees.md#what-we-do-not-promise) says it: that a file can come from anybody, times that depend on
a secret, memory that isn't wiped, and a hidden file that is left after `kill -9`. Tell us all the same if you can use one of the times. A
hole in the format belongs to [age](https://age-encryption.org), and one in Rattle's compiler or in AnTT to
[Rattle](https://github.com/anthropics/rattle).

## How to report

Use "Report a vulnerability" on the Security tab of the repository, which is private. Please do not open a public issue before there is a
fix. Say the version, what you called, and what you saw. Never send a real key, passphrase or file: make new ones that show the fault.

Only the latest version is maintained.
