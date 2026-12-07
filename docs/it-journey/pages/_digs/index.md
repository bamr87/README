---
author: bamr87
categories:
- digs
date: '2026-09-26T21:21:40.000Z'
description: 'Published Git archaeology: one bounded reading of a bamr87 repository''s
  history, with the commits kept separate from the inference.'
draft: false
excerpt: A shelf for the repository's own history, one bounded dig at a time.
lastmod: '2026-09-26T21:21:40.000Z'
permalink: /digs/
render_with_liquid: true
source_file: pages/_digs/index.md
source_repo: bamr87/it-journey
source_url: https://github.com/bamr87/it-journey/blob/main/pages/_digs/index.md
tags:
- git
- archaeology
title: Digs
---
A dig is a published reading of Git history. Each installment names one bamr87 repository and one commit range on or after 2020-01-01. The commits are the evidence. The prose may interpret them, but it has to say when it is inferring.

## Published digs

{% assign items = site.digs | where_exp: 'item', 'item.repository' | where_exp: 'item', 'item.draft != true' | sort: 'range_start' %}
{% if items.size > 0 %}
<ul>
{% for item in items %}
  <li><a href="{{ item.url | relative_url }}">{{ item.title | escape }}</a> — <code>{{ item.repository | escape }}</code>, {{ item.range_start | escape }} to {{ item.range_end | escape }}</li>
{% endfor %}
</ul>
{% else %}
No published digs yet.
{% endif %}
