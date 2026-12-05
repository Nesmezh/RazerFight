//! Verified subset of GFPBHHBHBMA, original ARM64 IL2CPP metadata v31.
//! 0x31d0248 constructs key records 1..=150.
//! 0x31d0cf8 accepts a new down, resets +0x38, appends to +0x28/+0x10,
//! and trims that list to two. 0x31d0498 marks the key released.
//! 0x31d09f0 checks counters before incrementing them.
//! This is NOT a complete CMOEHGCMIHD snapshot or Move-condition evaluator.
//! Do not bind to a simulation frequency before verifying the native caller.

pub const GENERAL_RESET: u32 = 30;
pub const SEQUENCE_RESET: u32 = 15;
pub const KEY_COUNT: usize = 150;
pub const CONDITIONAL_DIRECTION_TABLE: [u8; 8] = [5,6,7,8,1,2,3,4];

#[derive(Debug, Default, PartialEq, Eq)]
pub struct Reset {
    /// Native call to CMOEHGCMIHD.BCDGMAJIHMI. Its complete
    /// field effects are not part of this recovered subset.
    pub general: bool,
    pub sequence: bool,
}

#[derive(Debug)]
pub struct NativeKeyHistory {
    pressed: [bool; KEY_COUNT],
    recent: Vec<u8>,
    general_age: u32,
    sequence_age: u32,
}
impl Default for NativeKeyHistory {
    fn default() -> Self {
        Self { pressed: [false; KEY_COUNT], recent: Vec::with_capacity(2),
            general_age: 0, sequence_age: 0 }
    }
}
impl NativeKeyHistory {
    fn index(key: u8) -> Option<usize> {
        (key >= 1 && usize::from(key) <= KEY_COUNT).then(|| usize::from(key)-1)
    }
    /// True only when the original key-record down flag changes false->true.
    /// Input must already use the native key identity (not a guessed
    /// player-relative direction or an unmapped Unity touch).
    pub fn press(&mut self, key: u8) -> bool {
        let Some(i) = Self::index(key) else { return false };
        if self.pressed[i] { return false; }
        self.pressed[i] = true;
        self.sequence_age = 0;
        self.recent.push(key);
        if self.recent.len() > 2 { self.recent.remove(0); }
        true
    }
    pub fn release(&mut self, key: u8) {
        if let Some(i) = Self::index(key) { self.pressed[i] = false; }
    }
    pub fn is_pressed(&self, key: u8) -> bool {
        Self::index(key).is_some_and(|i| self.pressed[i])
    }
    /// Raw press identities, not a fully evaluated Tap/Hold sequence.
    pub fn recent(&self) -> &[u8] { &self.recent }
    pub fn ages(&self) -> (u32,u32) { (self.general_age,self.sequence_age) }
    /// One invocation of 0x31d09f0, not elapsed milliseconds.
    /// Reset at equality for the general counter and >= for sequence.
    /// Return the general clear request rather than inventing the
    /// not-yet-recovered snapshot clear semantics.
    pub fn advance(&mut self) -> Reset {
        let mut result = Reset::default();
        if self.general_age == GENERAL_RESET {
            result.general = true;
            self.general_age = 0;
        }
        if self.sequence_age >= SEQUENCE_RESET {
            self.recent.clear();
            self.sequence_age = 0;
            result.sequence = true;
        }
        self.general_age += 1;
        self.sequence_age += 1;
        result
    }
}
/// CPPLNBDPBGM +0x12e controls this rotation. Its relation to player
/// orientation/settings must be recovered independently; do not use
/// this as a left/right-facing mirror.
pub fn conditional_direction(key: u8, rotate: bool) -> u8 {
    if rotate && (1..=8).contains(&key) { CONDITIONAL_DIRECTION_TABLE[usize::from(key-1)] }
    else { key }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn held_key_does_not_append_or_reset_age() {
        let mut b = NativeKeyHistory::default();
        assert!(b.press(3)); b.advance();
        assert!(!b.press(3));
        assert_eq!(b.recent(), &[3]);
        assert_eq!(b.ages(), (1,1));
        b.release(3);
        assert!(b.press(3));
        assert_eq!(b.recent(), &[3,3]);
        assert_eq!(b.ages(), (1,0));
    }
    #[test]
    fn only_two_latest_press_records_are_retained() {
        let mut b = NativeKeyHistory::default();
        for key in [3,7,3] { assert!(b.press(key)); b.release(key); }
        assert_eq!(b.recent(), &[7,3]);
        assert!(!b.press(0)); assert!(!b.press(151));
        assert!(b.press(150));
        assert_eq!(b.recent(), &[3,150]);
    }
    #[test]
    fn native_counter_boundaries_are_checked_before_increment() {
        let mut b = NativeKeyHistory::default();
        b.press(7);
        for _ in 0..15 { assert_eq!(b.advance(),Reset::default()); }
        assert_eq!(b.ages(), (15,15));
        assert_eq!(b.recent(), &[7]);
        assert_eq!(b.advance(), Reset { general:false, sequence:true });
        assert!(b.recent().is_empty());
        assert!(b.is_pressed(7)); // sequence clear is not a key release
        assert_eq!(b.ages(),(16,1));
        for _ in 0..14 { assert_eq!(b.advance(), Reset::default()); }
        assert_eq!(b.ages(),(30,15));
        assert_eq!(b.advance(), Reset { general:true, sequence:true });
        assert_eq!(b.ages(),(1,1));
    }
    #[test]
    fn direction_table_is_the_actual_eight_entry_elf_table() {
        assert_eq!([1,2,3,4,5,6,7,8].map(|k|conditional_direction(k,true)),CONDITIONAL_DIRECTION_TABLE);
        for k in 0..=150 {
            assert_eq!(conditional_direction(k,false), k);
            assert_eq!(conditional_direction(conditional_direction(k,true),true),k);
        }
    }
}
