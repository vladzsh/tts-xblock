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
    var tinyMceEditor = null;

    // Initialize TinyMCE on HTML Content textarea
    var $htmlTextarea = $('#tts-html-content', element);
    if (typeof tinyMCE !== 'undefined') {
        var tinyCssLinks = [];
        $("link[rel=stylesheet][href*='tinymce']").filter("[href*='content']").each(function() {
            tinyCssLinks.push($(this).attr("href"));
        });

        var baseUrl = "";
        if (typeof baseUrl === 'undefined' || !baseUrl) {
            baseUrl = "/static/";
        }

        tinyMCE.baseURL = baseUrl + "js/vendor/tinymce/js/tinymce";
        tinyMCE.suffix = ".min";

        tinyMCE.init({
            target: $htmlTextarea[0],
            theme: "silver",
            skin: "studio-tmce5",
            schema: "html5",
            entity_encoding: "raw",
            convert_urls: false,
            content_css: tinyCssLinks.join(", "),
            valid_children: "+body[style]",
            valid_elements: "*[*]",
            extended_valid_elements: "*[*]",
            invalid_elements: "",
            plugins: "lists, link, image, codemirror",
            codemirror: {
                path: baseUrl + "js/vendor",
                disableFilesMerge: true,
                jsFiles: ["codemirror-compressed.js"],
                cssFiles: ["CodeMirror/codemirror.css"]
            },
            toolbar: "formatselect | bold italic underline | " +
                "alignleft aligncenter alignright | " +
                "bullist numlist outdent indent | link unlink image | code",
            block_formats: "Paragraph=p;Preformatted=pre;Heading 2=h2;Heading 3=h3;Heading 4=h4",
            width: '100%',
            height: '100%',
            menubar: false,
            statusbar: false,
            branding: false,
            browser_spellcheck: true,
            init_instance_callback: function(editor) {
                tinyMceEditor = editor;
            }
        });
    }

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

    // Helper: get HTML content from TinyMCE or fallback to textarea
    function getHtmlContent() {
        if (tinyMceEditor) {
            return tinyMceEditor.getContent();
        }
        return $htmlTextarea.val();
    }

    // Save button
    $('.tts-studio-save', element).on('click', function() {
        runtime.notify('save', {state: 'start'});

        var data = {
            display_name: $('#tts-display-name', element).val(),
            html_content: getHtmlContent(),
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

    // Cancel button
    $('.tts-studio-cancel', element).on('click', function() {
        if (tinyMceEditor) {
            tinyMceEditor.remove();
        }
        runtime.notify('cancel', {});
    });
}
