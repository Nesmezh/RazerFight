//! Instantaneous game frame cadence, not fixed simulation ticks.
pub(crate) fn frame_fps(seconds: f64) -> Option<u32> {
    // Ignore missing timestamps and app-resume gaps.
    if !seconds.is_finite() || seconds <= 0.0 || seconds > 2.0 { return None; }
    Some((1.0 / seconds).round().max(1.0) as u32)
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn measures_each_frame_without_waiting() {
        for hz in [30,60,120,45,90,24,60] {
            assert_eq!(frame_fps(1.0/f64::from(hz)),Some(hz));
        }
    }
    #[test]
    fn immediately_reports_slow_frames_and_recovery() {
        assert_eq!(frame_fps(0.1),Some(10));
        assert_eq!(frame_fps(0.4),Some(3));
        assert_eq!(frame_fps(1.0/120.0),Some(120));
    }
    #[test]
    fn rejects_invalid_or_suspended_timestamps() {
        for delta in [0.0,-1.0,f64::NAN,f64::INFINITY,5.0] {
            assert_eq!(frame_fps(delta),None);
        }
    }
}
