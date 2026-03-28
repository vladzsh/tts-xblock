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

    var $htmlTextarea = $('#tts-html-content', element);
    var baseAssetUrl = $(element).closest('.tts-studio-editor').data('base-asset-url') || '';
    var useImageModal = !!window.STUDIO_FRONTEND_IN_CONTEXT_IMAGE_SELECTION;
    var $imageModal = $('.modal-img-upload');

    // Rewrite /static/ links to base asset URL and vice versa
    function rewriteStaticLinks(content, fromPrefix, toPrefix) {
        if (!content || !fromPrefix || !toPrefix) return content;
        return content.replace(new RegExp(fromPrefix.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'g'), toPrefix);
    }

    // Image modal: handle submitted image from Studio picker
    function onImageSubmit(event) {
        if (!event.detail || !tinyMceEditor) return;
        var data = event.detail;
        if (data.src) {
            data.src = rewriteStaticLinks(data.src, '/static/', baseAssetUrl);
        }
        tinyMceEditor.insertContent(tinyMceEditor.dom.createHTML('img', data));
        $('body').removeClass('modal-open');
    }

    // Image modal: open Studio image picker
    function openImageModal() {
        if (!$imageModal.length || !tinyMceEditor) return;

        var img = $(tinyMceEditor.selection.getNode());
        var attrs = { baseAssetUrl: baseAssetUrl };

        if (img && img.is('img')) {
            attrs.src = rewriteStaticLinks(img.attr('src'), baseAssetUrl, '/static/');
            attrs.alt = img.attr('alt');
            attrs.width = parseInt(img.attr('width'), 10) || img[0].naturalWidth;
            attrs.height = parseInt(img.attr('height'), 10) || img[0].naturalHeight;
            attrs.style = img.attr('style');
        }

        $('body').addClass('modal-open');
        $imageModal[0].dispatchEvent(new CustomEvent('openModal', {
            bubbles: true,
            detail: attrs
        }));
    }

    // Initialize TinyMCE
    function initTinyMCE(tinymce) {
        var toolbarConfig = "formatselect | bold italic underline | " +
            "alignleft aligncenter alignright | " +
            "bullist numlist outdent indent | link unlink " +
            (useImageModal ? "insertImage" : "image") + " | code";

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
            toolbar: toolbarConfig,
            block_formats: "Paragraph=p;Preformatted=pre;Heading 2=h2;Heading 3=h3;Heading 4=h4",
            width: '100%',
            height: '100%',
            menubar: false,
            statusbar: false,
            branding: false,
            browser_spellcheck: true,
            setup: function(editor) {
                if (useImageModal) {
                    editor.ui.registry.addButton('insertImage', {
                        tooltip: 'Insert/Edit Image',
                        icon: 'image',
                        onAction: openImageModal
                    });
                }
            },
            init_instance_callback: function(editor) {
                tinyMceEditor = editor;

                // Listen for image submissions from Studio modal
                if (useImageModal && $imageModal.length) {
                    $imageModal[0].addEventListener('submitForm', onImageSubmit);
                }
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
        error: function() {}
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
            if (useImageModal && $imageModal.length) {
                $imageModal[0].removeEventListener('submitForm', onImageSubmit);
            }
            tinyMceEditor.remove();
        }
        runtime.notify('cancel', {});
    });
}
