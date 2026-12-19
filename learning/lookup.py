"""Search a paused lesson without letting later chapters compete for the top results."""
from __future__ import annotations

import json
import logging

from . import excerpts
from .find import CATALOGUE, Finder, score


class Library(Finder):
    previews = None

    def _load(self):
        super()._load()
        self.previews = None
        if self.disabled:
            return
        try:
            if not excerpts.INDEX.is_file():
                return
            from .encoding import REVISION
            self.previews = excerpts.Excerpts(json.loads(excerpts.INDEX.read_bytes()),
                                              CATALOGUE.read_bytes(), REVISION)
        except (ValueError, OSError, TypeError, KeyError) as exc:
            # A stale preview index must never suppress a valid chapter match.
            logging.getLogger(__name__).warning("Search previews unavailable (%s)", type(exc).__name__)

    def warm(self):
        """Load optional local weights once, while the learner opens the dashboard."""
        with self.lock:
            if self.disabled or self.encoder is not None:
                return
            try:
                self._load()
                if not self.disabled:
                    for task in self.matrices:
                        getattr(self.encoder, task)("")
            except Exception as exc:
                self.disabled = True
                self.encoder = None
                logging.getLogger(__name__).warning("Local search unavailable (%s)", type(exc).__name__)

    def search(self, phrase, *, preview=False):
        return self._matches(phrase, None, preview)

    def within(self, phrase, lesson, topics, *, preview=False):
        return self._matches(phrase, {f"{lesson}.{i}" for i in topics}, preview)

    def _matches(self, phrase, allowed, preview):
        """Select permitted chapters before scoring. A preview never affects rank or visibility."""
        if (allowed is not None and not allowed) or not isinstance(phrase, str) or len(phrase)>180 or len(phrase.strip())<2:
            return []
        with self.lock:
            if self.disabled:
                return None
            try:
                if self.encoder is None:
                    self._load()
                if self.disabled:
                    return None
                keys=self.data["keys"]
                ids=[i for i,key in enumerate(keys) if allowed is None or key in allowed]
                if not ids:
                    return []
                vectors={key:table[ids] for key,table in self.matrices.items()}
                queries={task:getattr(self.encoder,task)(phrase.strip()) for task in vectors}
                values=score(vectors,queries)
                ranked=sorted(zip(ids,values),key=lambda pair:-pair[1])
                hits=[]
                for i,value in ranked[:3]:
                    if float(value)<self.data["minimum"]:
                        break
                    lesson, topic = keys[i].rsplit(".",1)
                    hit = {"lesson":lesson, "topic":int(topic)}
                    hits.append(hit)
                if preview and self.previews is not None and "query" in queries:
                    try:
                        return [dict(hit, preview=self.previews.evidence(
                            f'{hit["lesson"]}.{hit["topic"]}', queries["query"])) for hit in hits]
                    except (ValueError, TypeError, LookupError) as exc:
                        logging.getLogger(__name__).warning("Search previews unavailable (%s)", type(exc).__name__)
                        self.previews = None
                return hits
            except Exception as exc:
                # A provider exception can contain the entire search phrase.
                logging.getLogger(__name__).warning("Scoped search unavailable (%s)",type(exc).__name__)
                return None
