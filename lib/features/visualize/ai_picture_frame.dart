/// The AI picture page (`/visualize/?p=<client>&embed=1`) inside the app: an
/// iframe in the browser, a WebView on a tablet. Both expose the same
/// [AiPictureFrame] API.
library;

export 'ai_picture_frame_io.dart'
    if (dart.library.js_interop) 'ai_picture_frame_web.dart';
