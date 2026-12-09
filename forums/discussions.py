def heading_discussions(headings, entries):
    """Group replies under current headings and keep detached discussions readable."""
    sections = {heading["anchor"]: {**heading, "entries": []} for heading in headings}
    general = []
    for entry in entries:
        section = sections.get(entry.heading_anchor)
        if section and section["title"] == entry.heading_title:
            section["entries"].append(entry)
        else:
            general.append(entry)
    return list(sections.values()), general
