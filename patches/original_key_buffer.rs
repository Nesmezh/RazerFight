//! Verified subset of GFPBHHBHBMA, original ARM64 IL2CPP metadata v31.
//! 0x31d0248 constructs key records 1..=150.
//! 0x31d0cf8 accepts a new down, resets +0x38, appends to +0x28/+0x10,
//! and trims that list to two. 0x31d0498 marks the key released.
//! 0x31d09f0 checks counters before incrementing them.
//! This is NOT a complete CMOEHGCMIHD snapshot or Move-condition evaluator.
//! Do not bind to a simulation frequency before verifying the native caller.

pub const GENERAL_RESET: u32 = 30;
pub const SEQUENCE_RESET: u32 = 15;
// GFPBHHBHBMA.PIDPFINMDOG, verified in metadata v31.
// Fifteen native ticks correspond to this declared interval; the
// existing Rust port advances combat on a 60 Hz fixed schedule.
pub const SOURCE_SEQUENCE_SECONDS: f32 = 0.25;
pub const KEY_COUNT: usize = 150;
pub const CONDITIONAL_DIRECTION_TABLE: [u8; 8] = [5,6,7,8,1,2,3,4];

#[derive(Debug, Default, PartialEq, Eq)]
pub struct Reset {
    /// Native call to CMOEHGCMIHD.BCDGMAJIHMI. Its complete
    /// field effects are not part of this recovered subset.
    pub general: bool,
    pub sequence: bool,
}

/// CMOEHGCMIHD.JHNMJNMKHGE discriminants. The source recomputes
/// this on a newly accepted press, not on every held input.
#[derive(Clone,Copy,Debug,Default,PartialEq,Eq)]
pub enum SequenceMode { #[default] Both=0, Sequence=1 }
/// Verified subset of the native snapshot: ordered +0x10,
/// held +0x18 and mode +0x28. The +0x20 release-event list
/// and complete matcher still need a separate migration.
#[derive(Clone,Debug,Default,PartialEq,Eq)]
pub struct Snapshot {
    pub recent: Vec<u8>,
    pub held: Vec<u8>,
    pub mode: SequenceMode,
}
impl Snapshot {
    fn classify(&mut self) {
        self.mode = if self.recent.len()==1 || self.recent.iter().any(|k|self.held.contains(k)) {
            SequenceMode::Both
        } else { SequenceMode::Sequence };
    }
}
#[derive(Debug)]
pub struct NativeKeyHistory {
    pressed: [bool; KEY_COUNT],
    snapshot: Snapshot,
    general_age: u32,
    sequence_age: u32,
}
impl Default for NativeKeyHistory {
    fn default() -> Self {
        Self { pressed: [false; KEY_COUNT], snapshot: Snapshot::default(),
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
        self.snapshot.recent.push(key);
        if self.snapshot.recent.len() > 2 { self.snapshot.recent.remove(0); }
        // GMCMNJPELLH calls BCDGMAJIHMI, EIOAPICFLPF and GMKGCBHJBHI.
        // Clear mode and rebuild the held list from records in ID order.
        self.snapshot.mode = SequenceMode::Both;
        self.rebuild_held();
        self.snapshot.classify();
        true
    }
    pub fn release(&mut self, key: u8) {
        if let Some(i) = Self::index(key) { self.pressed[i] = false; }
    }
    pub fn is_pressed(&self, key: u8) -> bool {
        Self::index(key).is_some_and(|i| self.pressed[i])
    }
    /// Raw press identities, not a fully evaluated Tap/Hold sequence.
    pub fn recent(&self) -> &[u8] { &self.snapshot.recent }
    pub fn snapshot(&self) -> &Snapshot { &self.snapshot }
    fn rebuild_held(&mut self) {
        self.snapshot.held.clear();
        for (i,pressed) in self.pressed.iter().enumerate() {
            if *pressed { self.snapshot.held.push((i+1) as u8); }
        }
    }
    pub fn ages(&self) -> (u32,u32) { (self.general_age,self.sequence_age) }
    /// One invocation of 0x31d09f0, not elapsed milliseconds.
    /// Reset at equality for the general counter and >= for sequence.
    /// BCDGMAJIHMI clears +0x18/+0x20 and mode, but NOT +0x10.
    /// EIOAPICFLPF then rebuilds held records. The release list remains
    /// outside this subset; do not use it as a complete Tap/Hold matcher.
    pub fn advance(&mut self) -> Reset {
        let mut result = Reset::default();
        if self.general_age == GENERAL_RESET {
            result.general = true;
            self.snapshot.held.clear();
            self.snapshot.mode = SequenceMode::Both;
            self.general_age = 0;
        }
        if self.sequence_age >= SEQUENCE_RESET {
            self.snapshot.recent.clear();
            self.sequence_age = 0;
            result.sequence = true;
        }
        self.rebuild_held();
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
    fn source_snapshot_preserves_press_history_but_rebuilds_held_in_key_order() {
        let mut b=NativeKeyHistory::default();
        b.press(7);b.press(3);
        assert_eq!(b.snapshot().recent,&[7,3]);
        assert_eq!(b.snapshot().held,&[3,7]);
        assert_eq!(b.snapshot().mode,SequenceMode::Both);
        b.release(7);b.advance();
        assert_eq!(b.snapshot().held,&[3]);
        b.release(3);b.advance();
        assert!(b.snapshot().held.is_empty());
        assert_eq!(b.snapshot().recent,&[7,3]);
        assert_eq!(b.snapshot().mode,SequenceMode::Both);
        let mut snapshot=b.snapshot().clone();
        snapshot.classify();
        assert_eq!(snapshot.mode,SequenceMode::Sequence);
        b.press(3);
        assert_eq!(b.snapshot().recent,&[3,3]);
        assert_eq!(b.snapshot().mode,SequenceMode::Both);
    }
    #[test]
    fn general_clear_keeps_recent_when_sequence_counter_has_not_expired() {
        let mut b=NativeKeyHistory::default();
        for _ in 0..29 {b.advance();}
        assert!(b.press(7));b.advance();
        assert_eq!(b.ages(),(30,1));
        assert_eq!(b.advance(),Reset{general:true,sequence:false});
        assert_eq!(b.snapshot().recent,&[7]);
        assert_eq!(b.snapshot().held,&[7]);
        assert_eq!(b.ages(),(1,2));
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
