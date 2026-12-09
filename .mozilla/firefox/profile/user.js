// Override locale-provided time format
user_pref("intl.date_time.pattern_override.connector_short", "{1} {0}");
user_pref("intl.date_time.pattern_override.date_full", "yyyy-MM-dd (EEEEEE)");
user_pref("intl.date_time.pattern_override.date_long", "yyyy-MM-dd");
user_pref("intl.date_time.pattern_override.date_medium", "yyyy-MM-dd");
user_pref("intl.date_time.pattern_override.date_short", "MM-dd");
user_pref("intl.date_time.pattern_override.time_full", "yyyy-MM-dd HH:mm Z z");
user_pref("intl.date_time.pattern_override.time_long", "yyyy-MM-dd HH:mm v");
user_pref("intl.date_time.pattern_override.time_medium", "HH:mm");
user_pref("intl.date_time.pattern_override.time_short", "HH:mm");
user_pref("network.http.response.timeout", 0);

// Show history before suggestions in URL bar
user_pref("browser.urlbar.showSearchSuggestionsFirst", false);

// Set compact mode
user_pref("browser.compactmode.show", true);
user_pref("browser.uidensity", 1);

// Bookmarks always visible
user_pref("browser.toolbars.bookmarks.visibility", "always");

// VA-API
user_pref("media.ffmpeg.vaapi.enabled", true);
user_pref("gfx.webrender.all", true);


// No "… is now full screen" banner, no zoom animation when entering fullscreen
user_pref("full-screen-api.warning.timeout", 0);
user_pref("full-screen-api.transition-duration.enter", "0 0");
user_pref("full-screen-api.transition-duration.leave", "0 0");

// Smooth wheel scrolling: animate toward each hi-res wheel step instead of jumping
user_pref("general.smoothScroll.msdPhysics.enabled", true);

// Wheel speed: the hi-res wheel is now scaled correctly (1/15 notch per step),
// which felt slow; 190% restores the earlier speed
user_pref("mousewheel.default.delta_multiplier_y", 190);
