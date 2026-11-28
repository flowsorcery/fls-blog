# fls-blog

The source of the FlowSorcery blog, <https://blog.flowsorcery.com>. A static
site built with [Zola](https://www.getzola.org) 0.23.6 and published by
GitHub Pages once the steps under "Going live" are done.

## Write a post

A post is a file in `content/posts/`, named `<date>-<slug>.md`. It goes live
when its pull request is merged into `main`.

Its front matter looks like this:

    +++
    title = "States are durations, events are moments"
    date = 2026-12-15
    description = "A state handler that waits breaks three guarantees at once. The fix is one producer task and one event."
    [extra]
    source_chapter = "book-1/kdp-project/manuscript/chapters/chapter-07.md"
    source_lines = "27-121"
    card = "posts/states-are-durations/card.png"
    +++

- `title`, `date` and `description` are required. The description is the
  one-line summary on the home page's card and in the social preview.
- `date` is the publishing day: a Tuesday, and never from December 24 to
  January 1.
- `[extra] source_chapter` and `[extra] source_lines` name the chapter and the
  lines of the book the post was condensed from, so the plan can trace it.
- `[extra] card` names the post's social preview image. A post without it
  gets a text preview.

The figure goes in `static/posts/<slug>/figure.svg` and the social card in
`static/posts/<slug>/card.png`. Make the card from the figure and the title:

    python3 scripts/make_card.py content/posts/<date>-<slug>.md

That writes the 1200x630 image and adds the `card` line to the front matter.
A `card` line whose file is missing fails the build.

### What a post must hold to

- 1,000 to 1,500 prose words. Code, the figure's path and link targets do not
  count.
- Exactly one figure, and at least one fenced code block. Until the
  FlowSorcery repositories are public, the code names crates.io crates only.
- Second person, American spelling, and none of `simply`, `just`, `obviously`,
  `easy`, `we` or `our`.
- No placeholder left in the text.
- A last section `## One next step` with exactly one link.

### Check a post

The checker lives in the hub, not here: `marketing/tools/check_post.py` in
`fls-workspace`. Run it on the post before you open its pull request, and
again after your edit pass:

    python3 marketing/tools/check_post.py /path/to/fls-blog/content/posts/<date>-<slug>.md

It prints `OK <path>: <n> prose words`, or one `FAIL` line per rule the post
breaks. The placeholder and spelling lines name the line they refer to; the
others do not.

### Code blocks

Zola highlights fenced code, and the build fails on a fence whose language it
does not know, because `zola.toml` sets `error_on_missing_language = true`.
Write the language after the fence: `rust`, `toml`, `bash`, `text`, `yaml`
and `xml` are accepted. `smc`, `smct` and `svg` are not, so use a plain fence
for those.

## Build locally

Download Zola 0.23.6 from <https://github.com/getzola/zola/releases>, then:

    zola build     # writes ./public
    zola check     # validates internal links
    zola serve     # preview at http://127.0.0.1:1111

## Going live

Nothing here happens by itself. Each step is the owner's.

1. Put your Buttondown subscribe URL in `zola.toml` as `buttondown_embed_url`.
   Until it is set, no page shows a signup form or a Subscribe link.
2. Make the repository public. GitHub Pages on a free plan needs a public
   repository, and from that moment the drafts in open pull requests are
   readable.

       gh repo edit flowsorcery/fls-blog --visibility public --accept-visibility-change-consequences

3. In the repository's Settings, under Pages, set Build and deployment,
   Source, to GitHub Actions.
4. On that page, under Custom domain, enter `blog.flowsorcery.com`. There is
   no `CNAME` file: a custom workflow ignores one.
5. Under Actions, re-run the latest run of "Publish the blog". Its build job
   passes. Its deploy job fails, and does until Pages is enabled.
6. Point `blog.flowsorcery.com` at GitHub Pages with a CNAME record whose
   value is `flowsorcery.github.io`.
7. Confirm the result:

       gh run list -R flowsorcery/fls-blog --limit 1                   # success
       curl -sI https://blog.flowsorcery.com/ | head -1                 # HTTP/2 200
       curl -s https://blog.flowsorcery.com/ | grep -c 'class="signup"'  # 1

8. Update two rows in the hub, which until then say the repository is private
   and the site not live: the Blog row of `AGENTS.md` and the `fls-blog` row
   of `GLOSSARY.md`. Commit the change in the hub.

The private working files (the calendar, the newsletter issues, the social
queue) are not in this repository.
