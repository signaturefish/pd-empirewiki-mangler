import argparse
import logging
from datetime import datetime
import re

from lxml import etree

# Notes
# You can export a page from the wiki here: https://www.profounddecisions.co.uk/empire-wiki/Special:Export
# You can list all the pages in the wiki here: https://www.profounddecisions.co.uk/empire-wiki/Special:AllPages
# If you drive the form correctly, you can also export categories (e.g. "Synod Judgements")

# We dumped the essentials of the wiki to file for processing, and that's what this script is designed to process.
# To replicate, copy-paste the page names on Special:AllPages (following "next" links until done) into the
# Special:Export page, selecting "Current revision only" and "save as file". It's 51MB so not committed here.

class ContentCache(object):
    # We're likely to want this later.
    def __init__(self, cachefile: str) -> None:
        pass

class WikiPage(object):
    """
    Data class to represent a page from the wiki.  NOT revision-aware, we only represent the latest revision.
    """

    CATEGORY_REGEX = r"\[\[Category:([A-Za-z0-9 -]+)\]\]"

    _title: str = None        # Page display-title
    _pageid: int = None       # 
    _revisionid: int = None   # 
    _r_parent: int = None       #
    _r_timestamp: datetime = None    # Timestamp of last edit
    _r_contributor: str = None  # Contributor of last edit
    _r_comment: str = None       # The comment on this revision, if any
    _r_format: str = None       # MIMEtype of the "text" property
    _r_origin: int = None       #
    _r_text: str = None         # The actual text of the page (maybe)
    _redirect: str = None     # Alternatively, a pointer to the actual page
    _r_sha1: str = None         # SHA1 hash of the revision
    _categories: list = None  # List of "Category:" entries

    _is_redirect: bool = False # If true, this is a redirect to a different page

    def __init__(self, title: str, elem: etree.Element) -> None:
        self._title = title

        # Scan basic properties
        for child in elem:
            if child.tag == "id":
                self._pageid = int(child.text)
            elif child.tag == "title":
                pass # Page title, we already have that.
            elif child.tag == "ns":
                pass # Namespace declaration, not interesting
            elif child.tag == "redirect":
                self._redirect = child.get("title")
                self._is_redirect = True
            elif child.tag == "revision":
                for rchild in child:
                    if rchild.tag == "id":
                        self._revisionid = int(rchild.text)
                    elif rchild.tag == "parentid":
                        self._r_parent = int(rchild.text)
                    elif rchild.tag == "timestamp":
                        self._r_timestamp = datetime.fromisoformat(rchild.text)
                    elif rchild.tag == "contributor":
                        pass # TODO: Need to handle this later.
                    elif rchild.tag == "comment":
                        self._r_comment = rchild.text
                    elif rchild.tag == "format":
                        self._r_format = rchild.text
                    elif rchild.tag == "origin":
                        self._r_origin = rchild.text
                    elif rchild.tag == "text":
                        self._r_text = rchild.text
                    elif rchild.tag == "sha1":
                        self._r_sha1 = rchild.text
                    else:
                        pass # Ignore other tags
            else:
                print(f"Skipped mystery tag {child.tag} on page \"{title}\"")

        # Process categories
        if self.text is not None:
            self._categories = re.findall(self.CATEGORY_REGEX, self.text) # TODO: Category processing only retrieves a subset?
            # Looks like we don't match hyphens correctly, and some Category tags contain lists.
            
    @property
    def title(self):
        return self._title

    @property
    def pageid(self):
        return self._pageid
    
    @property
    def text(self):
        return self._r_text

    @property
    def categories(self):
        return self._categories

    def __str__(self):
        return f"ID: {self.pageid}, title: {self._title}"

class EmpireWikiData(object):
    
    def __init__(self, cachefile: Optional[str] = None) -> None:
        self.cache = ContentCache(cachefile)
    
    def build_from_xml_dump(self, filename: str) -> None:
        """
        Given a dump from https://www.profounddecisions.co.uk/empire-wiki/Special:Export, process and cache it.
        """
        pages = {}

        print(f"Loading {filename}...")
        dump = etree.parse(filename)
        print("done!")
        root = dump.getroot()
        root = self._strip_namespaces(root)
        print(f"{len([x for x in root if x.tag == "page"])} pages in dump. Processing...")
        for child in root:
            if etree.QName(child.tag).localname == "page":
                title = child.find("title").text
                wp = WikiPage(title, child)
                pages[title] = wp
        print(f"{len(pages)} WikiPages processed.")
        print()
        all_categories = []
        for k, v in pages.items():
            all_categories.extend(v.categories)
        all_categories = list(set(all_categories))
        all_categories.sort()
        print(all_categories)
        print(f"({len(all_categories)} categories)")
    
    def _strip_namespaces(self, data: etree.ElementTree) -> etree.ElementTree:
        """
        LXML tags all elements with their namespace, which makes tree traversal awkward. Let's strip those.

        https://stackoverflow.com/questions/18159221/remove-namespace-and-prefix-from-xml-in-python-using-lxml
        """
        for elem in data.getiterator():
            # Skip comments and processing instructions,
            # because they do not have names
            if not (
                isinstance(elem, etree._Comment)
                or isinstance(elem, etree._ProcessingInstruction)
            ):
                # Remove a namespace URI in the element's name
                elem.tag = etree.QName(elem).localname
        # Remove unused namespace declarations
        etree.cleanup_namespaces(data)
        return data

if __name__ == "__main__":

    CACHEFILE=".cachefile.json"

    args = argparse.ArgumentParser()

    args.add_argument("--load-dumpfile", help="Load a dumped .xml file and try to parse information from it.")
    args.add_argument("--disable-cache", action="store_true", default=False, help="Be mean to the server, refetch everything.")
    args.add_argument("--cachefile", help="Change the location of the cachefile (default is .cachefile.pickle)")

    args = args.parse_args()

    db = None
    if args.disable_cache:
        db = EmpireWikiData()
    else:
        filename = args.cachefile if args.cachefile else CACHEFILE
        db = EmpireWikiData(filename)
    
    if db is None:
        raise Exception("Failed to initialise DB!")

    if args.load_dumpfile:
        db.build_from_xml_dump(args.load_dumpfile)