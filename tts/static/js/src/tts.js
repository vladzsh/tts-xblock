/* Javascript for TTSXBlock student view — custom audio player. */
function TTSXBlock(runtime, element) {
    var audio = $('.tts-audio-el', element)[0];
    if (!audio) return;

    var $playBtn = $('.tts-play-btn', element);
    var $iconPlay = $('.tts-icon-play', element);
    var $iconPause = $('.tts-icon-pause', element);
    var $time = $('.tts-time', element);
    var $duration = $('.tts-duration', element);
    var $progress = $('.tts-progress', element);
    var $fill = $('.tts-progress-fill', element);
    var $volBtn = $('.tts-volume-btn', element);
    var $iconVol = $('.tts-icon-vol', element);
    var $iconMute = $('.tts-icon-mute', element);

    function fmt(s) {
        var m = Math.floor(s / 60);
        var sec = Math.floor(s % 60);
        return m + ':' + (sec < 10 ? '0' : '') + sec;
    }

    audio.addEventListener('loadedmetadata', function() {
        $duration.text(fmt(audio.duration));
    });

    audio.addEventListener('timeupdate', function() {
        $time.text(fmt(audio.currentTime));
        var pct = audio.duration ? (audio.currentTime / audio.duration) * 100 : 0;
        $fill.css('width', pct + '%');
    });

    audio.addEventListener('ended', function() {
        $iconPlay.show();
        $iconPause.hide();
    });

    $playBtn.on('click', function() {
        if (audio.paused) {
            audio.play();
            $iconPlay.hide();
            $iconPause.show();
        } else {
            audio.pause();
            $iconPlay.show();
            $iconPause.hide();
        }
    });

    $progress.on('click', function(e) {
        var rect = $progress[0].getBoundingClientRect();
        var pct = (e.clientX - rect.left) / rect.width;
        audio.currentTime = pct * audio.duration;
    });

    $volBtn.on('click', function() {
        audio.muted = !audio.muted;
        $iconVol.toggle(!audio.muted);
        $iconMute.toggle(audio.muted);
    });

    // Autoplay on page load (only in LMS, not in Studio)
    var isStudio = window.location.pathname.indexOf('/container/') !== -1
                || $(element).closest('.studio-xblock-wrapper').length > 0
                || $(element).closest('.modal-window').length > 0;
    if (!isStudio) {
        audio.play().then(function() {
            $iconPlay.hide();
            $iconPause.show();
        }).catch(function() {
            // Browser blocked autoplay — user must click play manually
        });
    }
}
