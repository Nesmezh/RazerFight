//! Game frame cadence, not fixed simulation ticks.
#[derive(Default)]
pub(crate) struct FrameSample { frames: u32, seconds: f64 }
impl FrameSample {
    pub(crate) fn reset(&mut self) { *self = Self::default(); }
    pub(crate) fn push(&mut self, seconds: f64) -> Option<u32> {
        if !seconds.is_finite() || seconds <= 0.0 { return None; }
        if seconds > 2.0 { self.reset(); return None; }
        self.frames += 1;
        self.seconds += seconds;
        if self.seconds + 1e-9 < 0.5 { return None; }
        let fps = (f64::from(self.frames) / self.seconds).round() as u32;
        self.reset();
        Some(fps)
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn measures_30_60_120() {
        for hz in [30,60,120] {
            let mut s = FrameSample::default();
            for _ in 1..hz/2 { assert_eq!(s.push(1.0/f64::from(hz)),None); }
            assert_eq!(s.push(1.0/f64::from(hz)),Some(hz));
        }
    }
    #[test]
    fn weights_variable_frames() {
        let mut s=FrameSample::default();
        assert_eq!(s.push(0.1),None);
        assert_eq!(s.push(0.4),Some(4));
    }
    #[test]
    fn resets_on_suspend_or_disable() {
        let mut s=FrameSample::default();
        assert_eq!(s.push(0.3),None);
        s.reset();
        assert_eq!(s.push(0.3),None);
        assert_eq!(s.push(5.0),None);
        assert_eq!(s.push(f64::NAN),None);
        assert_eq!(s.push(0.5),Some(2));
    }
}
