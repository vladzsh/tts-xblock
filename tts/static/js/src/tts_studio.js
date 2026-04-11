/* Javascript for TTSXBlock Studio view. */
function TTSStudio(runtime, element) {

    var generateUrl = runtime.handlerUrl(element, 'generate_audio');
    var saveUrl = runtime.handlerUrl(element, 'save_settings');
    var voicesUrl = runtime.handlerUrl(element, 'get_voices');
    var languagesUrl = runtime.handlerUrl(element, 'get_languages');

    var $generateBtn = $('.tts-generate-btn', element);
    var $errorMsg = $('.tts-studio-error', element);
    var $preview = $('.tts-studio-preview', element);
    var $audioPlayer = $('.tts-audio-preview', element);
    var $voiceSelect = $('#tts-voice', element);
    var $langSelect = $('#tts-language', element);
    var tinyMceEditor = null;

    var $htmlTextarea = $('#tts-html-content', element);
    var $editor = $(element).closest('.tts-studio-editor');
    var baseAssetUrl = $editor.data('base-asset-url') || '';
    var courseKey = $editor.data('course-key') || '';

    // Upload image to Studio's content store, return asset URL
    function uploadImageToStudio(file, callback) {
        var formData = new FormData();
        formData.append('file', file);

        $.ajax({
            type: 'POST',
            url: '/assets/' + courseKey + '/',
            data: formData,
            processData: false,
            contentType: false,
            headers: {
                'X-CSRFToken': $.cookie('csrftoken')
            },
            success: function(response) {
                var assetUrl = response.asset && response.asset.url;
                if (!assetUrl && response.url) {
                    assetUrl = response.url;
                }
                if (assetUrl) {
                    callback(assetUrl);
                }
            },
            error: function() {
                alert('Image upload failed. Please try again.');
            }
        });
    }

    // TinyMCE file picker: opens native file dialog, uploads to Studio
    function filePicker(callback, value, meta) {
        if (meta.filetype !== 'image') return;

        var input = document.createElement('input');
        input.type = 'file';
        input.accept = 'image/*';

        input.addEventListener('change', function() {
            var file = input.files[0];
            if (!file) return;

            if (courseKey) {
                uploadImageToStudio(file, function(url) {
                    callback(url, { alt: file.name });
                });
            } else {
                var reader = new FileReader();
                reader.onload = function() {
                    callback(reader.result, { alt: file.name });
                };
                reader.readAsDataURL(file);
            }
        });

        input.click();
    }

    // Initialize TinyMCE
    function initTinyMCE(tinymce) {
        tinymce.init({
            target: $htmlTextarea[0],
            theme: "silver",
            skin: "studio-tmce5",
            schema: "html5",
            entity_encoding: "raw",
            convert_urls: false,
            valid_children: "+body[style]",
            valid_elements: "*[*]",
            extended_valid_elements: "*[*]",
            invalid_elements: "",
            plugins: "lists link image code",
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
            image_advtab: true,
            file_picker_types: 'image',
            file_picker_callback: filePicker,
            init_instance_callback: function(editor) {
                tinyMceEditor = editor;
            }
        });
    }

    // Load TinyMCE via require.js (same as edx-platform does)
    if (typeof require !== 'undefined') {
        require(['tinymce'], function(tinymce) {
            initTinyMCE(tinymce);
        });
    } else if (typeof tinyMCE !== 'undefined') {
        initTinyMCE(tinyMCE);
    }

    // Load voices, optionally filtered by language
    function loadVoices(lang) {
        var currentVoice = $voiceSelect.val();
        var data = {};
        if (lang) {
            data.lang = lang;
        }
        $.ajax({
            type: "POST",
            url: voicesUrl,
            data: JSON.stringify(data),
            success: function(response) {
                if (response.voices) {
                    $voiceSelect.empty();
                    response.voices.forEach(function(voice) {
                        var id = voice.id || voice;
                        var name = voice.name || voice;
                        var $option = $('<option>').val(id).text(name);
                        if (id === currentVoice) {
                            $option.prop('selected', true);
                        }
                        $voiceSelect.append($option);
                    });
                }
            },
            error: function() {}
        });
    }

    // Load languages on init
    $.ajax({
        type: "POST",
        url: languagesUrl,
        data: JSON.stringify({}),
        success: function(response) {
            if (response.languages) {
                response.languages.forEach(function(lang) {
                    var $option = $('<option>').val(lang.code).text(lang.name);
                    $langSelect.append($option);
                });
            }
        },
        error: function() {}
    });

    // Filter voices when language changes
    $langSelect.on('change', function() {
        var lang = $(this).val();
        loadVoices(lang || null);
    });

    // Load all voices on init
    loadVoices(null);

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
                    $audioPlayer.attr('src', 'data:audio/ogg;base64,' + response.audio_data);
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
