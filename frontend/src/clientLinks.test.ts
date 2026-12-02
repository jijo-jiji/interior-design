import { describe, expect, it } from 'vitest';
import { linksFor } from './clientLinks.ts';

describe("the header's client links", () => {
  it("send the client's own link and open their file in the visualizer", () => {
    expect(linksFor({ client_url: '/c/tok123', client_id: 'abcdefgh23', ai_pictures: 2 }, 'QT-1')).toEqual({
      clientPageHref: '/c/tok123', aiPictureHref: '/visualize/?p=abcdefgh23', aiPictures: 2,
    });
  });

  it('fall back to the quote-number page and no AI button for an older office', () => {
    expect(linksFor({}, 'QT-1')).toEqual({ clientPageHref: '/portal/?id=QT-1', aiPictureHref: null, aiPictures: 0 });
    expect(linksFor(undefined, 'QT-9')).toEqual({ clientPageHref: '/portal/?id=QT-9', aiPictureHref: null, aiPictures: 0 });
  });
});
