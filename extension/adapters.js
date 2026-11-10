/* Runs in the page MAIN world: the isolated world cannot read page Media Session metadata. */
(() => {
  const text = selector => document.querySelector(selector)?.textContent?.trim() || '';
  const split = (title, artist) => {
    const clean = title.split(/\s+\|\s+/)[0].trim();
    const parts = clean.match(/^(.+?)\s+[-–—]\s+(.+)$/);
    return parts ? {title: parts[2], artist: parts[1]} : {title: clean, artist: artist.replace(/\s*-\s*Topic$|VEVO$/i, '').trim()};
  };
  window.__lyricflowAdapters = {
    read(media) {
      const metadata = navigator.mediaSession?.metadata;
      let title = metadata?.title || '', artist = metadata?.artist || '', album = metadata?.album || '';
      let media_id = location.origin + location.pathname;
      if (location.hostname === 'music.youtube.com') {
        title = text('ytmusic-player-bar .title') || title;
        artist = text('ytmusic-player-bar .byline a') || artist;
        media_id = new URL(location.href).searchParams.get('v') || media_id;
      } else if (/(^|\.)youtube\.com$/.test(location.hostname)) {
        title = title || text('ytd-watch-metadata h1 yt-formatted-string') || text('h1.title yt-formatted-string');
        artist = artist || text('ytd-watch-metadata #channel-name a');
        ({title, artist} = split(title, artist));
        media_id = new URL(location.href).searchParams.get('v') || media_id;
      } else {
        // An element title is useful; a generic page title is not a song identity.
        title = title || media.getAttribute('title') || '';
        media_id += ':' + (media.currentSrc || '').split('?')[0].slice(-300);
      }
      const advertising = !!document.querySelector('.html5-video-player.ad-showing');
      if (advertising) { title = ''; artist = ''; media_id += ':advertisement'; }
      return {title: title.slice(0, 500), artist: artist.slice(0, 500), album: album.slice(0, 500),
        media_id: media_id.slice(0, 1000), duration: Number.isFinite(media.duration) ? Math.min(604800, media.duration) : 0};
    }
  };
})();
