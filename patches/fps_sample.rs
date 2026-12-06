//! Real game-frame cadence averaged over a one-second display window.
//! This does not control rendering or fixed simulation ticks.
pub(crate) const REFRESH_SECONDS:f64=1.0;
#[derive(Default)]
pub(crate) struct FpsSample {
    elapsed:f64,
    frames:u32,
}
#[derive(Debug,PartialEq,Eq)]
pub(crate) enum Sample {
    Pending,
    Ready(u32),
    Reset,
}
impl FpsSample {
    pub(crate) fn reset(&mut self) { *self=Self::default(); }
    pub(crate) fn push(&mut self,seconds:f64)->Sample {
        // Ignore missing timestamps and app-resume gaps.
        if !seconds.is_finite() || seconds<=0.0 || seconds>2.0 {
            self.reset();
            return Sample::Reset;
        }
        self.elapsed+=seconds;
        self.frames+=1;
        if self.elapsed+1e-9<REFRESH_SECONDS { return Sample::Pending; }
        let fps=(f64::from(self.frames)/self.elapsed).round().max(1.0) as u32;
        self.reset();
        Sample::Ready(fps)
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn stable_frame_rates_update_once_per_second() {
        for hz in [24,30,45,60,90,120,144] {
            let mut s=FpsSample::default();
            for _ in 0..2 {
                for _ in 1..hz {
                    assert_eq!(s.push(1.0/f64::from(hz)),Sample::Pending);
                }
                assert_eq!(s.push(1.0/f64::from(hz)),Sample::Ready(hz));
            }
        }
    }
    #[test]
    fn mixed_frame_times_measure_actual_frames_per_elapsed_second() {
        let mut s=FpsSample::default();
        for _ in 0..30 { assert_eq!(s.push(1.0/60.0),Sample::Pending); }
        for _ in 0..14 { assert_eq!(s.push(1.0/30.0),Sample::Pending); }
        assert_eq!(s.push(1.0/30.0),Sample::Ready(45));
    }
    #[test]
    fn real_slow_frames_are_counted() {
        let mut s=FpsSample::default();
        for _ in 0..4 { assert_eq!(s.push(0.2),Sample::Pending); }
        assert_eq!(s.push(0.2),Sample::Ready(5));
        assert_eq!(s.push(1.2),Sample::Ready(1));
    }
    #[test]
    fn invalid_or_suspended_timestamps_reset_partial_window() {
        let mut s=FpsSample::default();
        for delta in [0.0,-1.0,f64::NAN,f64::INFINITY,5.0] {
            assert_eq!(s.push(0.5),Sample::Pending);
            assert_eq!(s.push(delta),Sample::Reset);
            assert_eq!(s.push(0.5),Sample::Pending);
            assert_eq!(s.push(0.5),Sample::Ready(2));
        }
    }
    #[test]
    fn toggling_off_discards_previous_measurements() {
        let mut s=FpsSample::default();
        assert_eq!(s.push(0.8),Sample::Pending);
        s.reset();
        assert_eq!(s.push(0.2),Sample::Pending);
        assert_eq!(s.push(0.8),Sample::Ready(2));
    }
}
