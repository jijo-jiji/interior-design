/** What a quote from the office says about its client (see ProjectItem). */
type Linkable = { client_url?: string | null; client_id?: string | null; ai_pictures?: number };

/** Where the header's client links go: the client's own link when the quote has
 *  one (the office's quote-number page otherwise), and their file in the visualizer
 *  for AI pictures of their room. */
export const linksFor = (project: Linkable | undefined, quoteId: string) => ({
  clientPageHref: project?.client_url || `/portal/?id=${encodeURIComponent(quoteId)}`,
  aiPictureHref: project?.client_id ? `/visualize/?p=${encodeURIComponent(project.client_id)}` : null,
  aiPictures: project?.ai_pictures ?? 0,
});
