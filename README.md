# fls-blog

The source of the FlowSorcery blog, <https://blog.flowsorcery.com>. A static
site built with [Zola](https://www.getzola.org) 0.23.6 and published by
GitHub Pages.

## Publish a post

A post is a file in `content/posts/`, named `<date>-<slug>.md`. It goes live
when its pull request is merged into `main`.

## Build locally

Download Zola 0.23.6 from <https://github.com/getzola/zola/releases>, then:

    zola build     # writes ./public
    zola check     # validates internal links
    zola serve     # preview at http://127.0.0.1:1111

The private working files (the calendar, the newsletter issues, the social
queue) are not in this repository.
