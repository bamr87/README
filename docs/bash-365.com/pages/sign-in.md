---
author: Amr Abdel-Motaleb
date: 2026-11-28 12:00:00+00:00
description: Sign in to the BASH Consulting platform from one page that lists each
  hosted application and links to that application's own secure sign-in
draft: false
keywords:
- BASH Consulting sign in
- platform sign in
- client portal
- zer0-CMS sign in
- BASH platform access
- official BASH sign-in address
lastmod: 2026-11-28 12:00:00+00:00
layout: marketing
permalink: /sign-in/
sitemap: false
slug: sign-in
source_file: pages/sign-in.md
source_repo: bash-365/bash-365.com
source_url: https://github.com/bash-365/bash-365.com/blob/main/pages/sign-in.md
title: Sign in
---

{% assign open_services = site.data.platform.services | where: "enabled", true %}

## Choose where to sign in

{% if open_services.size > 0 %}
Each application signs you in on its own address, in its own way. BASH Consulting never asks for your password on this page.

<div class="list-group my-4">
  {% for service in open_services %}
  <a class="list-group-item list-group-item-action d-flex justify-content-between align-items-start gap-3" href="https://{{ service.host }}{{ service.sign_in }}" rel="noopener">
    <span>
      <span class="fw-bold d-block">Sign in to {{ service.title }}</span>
      <span>{{ service.summary }}</span>
    </span>
    <span class="badge text-bg-secondary">{{ service.host }}</span>
  </a>
  {% endfor %}
</div>
{% else %}
No application is open for sign-in yet. When one is, it is listed here with a link to its own sign-in.
{% endif %}

## Check the address before you sign in

In your browser's address bar, read the host name: the part between `https://` and the next `/`. On a BASH sign-in page it is exactly `bash-365.com`, or it ends in `.bash-365.com`, with the dot in front. Any other host is not a BASH sign-in page, however close it looks: `my-bash-365.com` and `bash-365.com.example.net` both fail the check. This page only links to addresses that pass it. If any other address asks for your BASH sign-in, close the page and [[bash-365.com/contact|tell us]].

## Ask for access

Access is by invitation. [[bash-365.com/contact|Book a free consultation]] to ask about it.
