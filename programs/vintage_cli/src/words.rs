//! Why a file was not opened, in words that say what is left to do.

use vintage::Refused;

const FOR_AGE: &str = "age or rage may still open it";

/// `has_passphrase` if one was typed, and otherwise keys were tried.
pub fn in_words(refused: Refused, has_passphrase: bool) -> String {
    match refused {
        Refused::NotEncrypted => "this is not a file in the format of age".to_string(),
        Refused::Header => format!("the first lines break the format: they were damaged, or another program wrote them. {FOR_AGE}"),
        Refused::LongHeader => format!("the first lines are longer than 2 MiB, more than age itself takes. {FOR_AGE}"),
        Refused::NotForUs if has_passphrase => {
            "the passphrase is wrong, or the first lines were damaged: these two look the same".to_string()
        }
        Refused::NotForUs => "none of these keys opens it: it is encrypted to others, or the first lines were damaged".to_string(),
        Refused::WeakShare => "somebody made this file so that everyone can read it, so nothing says who should. It was not opened".to_string(),
        Refused::TooCostly(work) if work > vintage::HIGHEST_WORK => {
            format!("the passphrase takes 2^{work} rounds of scrypt and as many KiB of memory, more than this program ever does. {FOR_AGE}")
        }
        Refused::TooCostly(work) => format!(
            "the passphrase takes 2^{work} rounds of scrypt and {} MiB of memory. If you trust the file, add `--max-work-factor {work}`",
            1_u64 << work.min(63) >> 10
        ),
        Refused::ChangedHeader => "the key fits, but the first lines were changed after the file was written".to_string(),
        Refused::Changed => "the content was damaged, the end is missing, or something was added behind the end".to_string(),
        Refused::Cut => "the end is missing: the file was cut".to_string(),
        Refused::Longer => "something was added behind the end, or a piece is missing".to_string(),
    }
}
