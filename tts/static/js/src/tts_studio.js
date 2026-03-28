/* Javascript for TTSXBlock Studio view. */
function TTSStudio(runtime, element) {

    var generateUrl = runtime.handlerUrl(element, 'generate_audio');
    var saveUrl = runtime.handlerUrl(element, 'save_settings');
    var voicesUrl = runtime.handlerUrl(element, 'get_voices');

    var $generateBtn = $('.tts-generate-btn', element);
    var $errorMsg = $('.tts-studio-error', element);
    var $preview = $('.tts-studio-preview', element);
    var $audioPlayer = $('.tts-audio-preview', element);
    var $voiceSelect = $('#tts-voice', element);

    // Load available voices on init
    var currentVoice = $voiceSelect.val();
    $.ajax({
        type: "POST",
        url: voicesUrl,
        data: JSON.stringify({}),
        success: function(response) {
            if (response.voices) {
                $voiceSelect.empty();
                response.voices.forEach(function(voice) {
                    var $option = $('<option>').val(voice).text(voice);
                    if (voice === currentVoice) {
                        $option.prop('selected', true);
                    }
                    $voiceSelect.append($option);
                });
            }
        },
        error: function() {
            // Keep the current voice option if API is unavailable
        }
    });

    // Generate Audio button
    $generateBtn.on('click', function() {
        var text = $('#tts-text', element).val().trim();
        if (!text) {
            $errorMsg.text('Please enter text for speech generation.').show();
            return;
        }

        $errorMsg.hide();
        $generateBtn.prop('disabled', true);
        $generateBtn.html('Generating... <span class="spinner"></span>');

        $.ajax({
            type: "POST",
            url: generateUrl,
            data: JSON.stringify({
                text: text,
                voice: $voiceSelect.val()
            }),
            success: function(response) {
                $generateBtn.prop('disabled', false);
                $generateBtn.text('Generate Audio');

                if (response.status === 'ok') {
                    $audioPlayer.attr('src', 'data:audio/mpeg;base64,' + response.audio_data);
                    $preview.show();
                    $audioPlayer[0].load();
                } else {
                    $errorMsg.text(response.message || 'Audio generation failed.').show();
                }
            },
            error: function() {
                $generateBtn.prop('disabled', false);
                $generateBtn.text('Generate Audio');
                $errorMsg.text('Request failed. Check TTS service availability.').show();
            }
        });
    });

    // Studio modal Save button handler
    // When Studio modal's Save is clicked, it triggers runtime.notify('save', {state: 'start'})
    // We intercept by hooking into the modal's save action
    var $modal = $(element).closest('.modal-window');
    $modal.find('.action-save').on('click', function(e) {
        e.preventDefault();

        runtime.notify('save', {state: 'start'});

        var data = {
            display_name: $('#tts-display-name', element).val(),
            html_content: $('#tts-html-content', element).val(),
            tts_text: $('#tts-text', element).val(),
            voice: $voiceSelect.val()
        };

        $.ajax({
            type: "POST",
            url: saveUrl,
            data: JSON.stringify(data),
            success: function(response) {
                if (response.status === 'ok') {
                    runtime.notify('save', {state: 'end'});
                }
            },
            error: function() {
                runtime.notify('error', {msg: 'Error saving settings.'});
            }
        });
    });
}
