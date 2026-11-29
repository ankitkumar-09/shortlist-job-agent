import re
from .embedding import encode
from .geography import contains, country_key, normalize
from .models import Preferences

FIELDS = "id,title,company,location,url,first_seen,description,region,countries,location_key,remote"
STOP = set("a an the and or to of i for in want work with as that me my looking find is are who can jobs job".split())

# Rank each retriever separately, then fuse ranks. The filter is shared by both
# retrievers so that an ineligible near neighbor cannot crowd out a valid role.
ELIGIBLE = """
  active
  AND (NOT %(intern)s OR internship)
  AND (%(remote)s <> 'only' OR remote)
  AND (%(remote)s <> 'onsite' OR (NOT remote AND position('hybrid' in location_key)=0))
  AND (%(city)s = '' OR position(%(city)s in location_key)>0 OR (%(remote)s IN ('include','only') AND remote))
  AND (%(days)s::int IS NULL OR first_seen >= now() - make_interval(days=>%(days)s::int))
  AND (%(country)s='' OR %(country)s=ANY(countries) OR position(' ' || %(country)s || ' ' in ' ' || regexp_replace(location_key, '[^[:alnum:]]+', ' ', 'g') || ' ')>0 OR
       (remote AND cardinality(countries)=0 AND
        (region IN ('','global') OR region = %(allowed_region)s OR %(allowed_region)s = '')))
"""


def excerpt(description, query, title=""):
    terms = set(re.findall(r"[\w+#]+", query.lower())) - STOP
    lines = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", description) if len(s.strip()) >= 15]
    if not lines:
        return description[:270] or title
    def score(line):
        words = set(re.findall(r"[\w+#]+", line.lower()))
        return len(terms & words) / max(1, len(words) ** 0.25)
    line = max(lines, key=score)
    # Keep the displayed evidence a verbatim substring of the normalized posting.
    return line if len(line) <= 320 else line[:320].rsplit(" ", 1)[0]


def public_job(row, prefs, detail=False):
    country = country_key(prefs.country)
    unconfirmed = country and country not in row["countries"] and not contains(row["location_key"], country) and row["region"] != "global"
    result = {key: row[key] for key in ("id","title","company","location","url","first_seen")}
    if unconfirmed:
        label = f"Eligibility for {prefs.country} unconfirmed"
    elif country and row["region"] != "global":
        label = f"Listed location matches {prefs.country}"
    elif row["remote"]:
        label = "Remote listed"
    else:
        label = "Listed location"
    result.update(evidence=excerpt(row["description"], prefs.query, row["title"]), eligibility=label)
    if detail:
        result["description"] = row["description"]
    return result


def lookup(conn, prefs: Preferences, mode="hybrid", query_vector=None, limit=5):
    if mode not in ("keyword", "vector", "hybrid"):
        raise ValueError("Unknown ranking mode")
    params = {"intern": prefs.internship, "remote": prefs.remote, "city": normalize(prefs.location),
              "days": prefs.new_days, "country": country_key(prefs.country), "query": prefs.query,
              "limit": limit}
    # A city plus a remote preference implies eligibility from that city's country.
    if not params["country"] and params["city"] and prefs.remote in ("only","include"):
        inferred = country_key(params["city"])
        if inferred != params["city"]:
            params["country"] = inferred
    regions = {"americas": {"united states","canada","brazil","mexico"}, "apac": {"india","australia","singapore","japan","south korea","china","taiwan"},
               "emea": {"united kingdom","germany","france","ireland","netherlands","spain","sweden","israel","poland","portugal","italy","switzerland"}}
    params["allowed_region"] = next((name for name, members in regions.items() if params["country"] in members), "")
    ctes = ["eligible AS NOT MATERIALIZED (SELECT * FROM jobs WHERE " + ELIGIBLE + ")"]
    sources = []
    if mode in ("keyword", "hybrid"):
        ctes.append("""q AS (SELECT to_tsquery('english', coalesce(string_agg(quote_literal(word), ' | '), '')) AS terms
            FROM unnest(tsvector_to_array(to_tsvector('english', %(query)s))) AS t(word))""")
        ctes.append("""kw AS (SELECT id, row_number() OVER (ORDER BY ts_rank_cd(e.terms,q.terms) DESC,id) AS pos
            FROM eligible e,q WHERE e.terms @@ q.terms ORDER BY pos LIMIT 80)""")
        sources.append("SELECT id,1.0/(60+pos) AS score FROM kw")
    if mode in ("vector", "hybrid"):
        params["vector"] = str(query_vector if query_vector is not None else encode([prefs.query or "job opportunity"])[0])
        conn.execute("SET LOCAL hnsw.iterative_scan = 'strict_order'")
        ctes.append("""neighbors AS (SELECT id,embedding <=> %(vector)s::vector AS distance FROM eligible
                      ORDER BY embedding <=> %(vector)s::vector LIMIT 80)""")
        ctes.append("""sem AS (SELECT id,row_number() OVER (ORDER BY distance,id) AS pos FROM neighbors)""")
        sources.append("SELECT id,1.0/(60+pos) AS score FROM sem")
    ctes.append("scores AS (SELECT id,sum(score) AS score FROM (" + " UNION ALL ".join(sources) + ") sources GROUP BY id)")
    return conn.execute("WITH " + ", ".join(ctes) + """
        SELECT """ + FIELDS + """ FROM scores JOIN eligible e USING (id)
        ORDER BY CASE WHEN %(country)s <> '' AND NOT (%(country)s=ANY(countries))
              AND position(' ' || %(country)s || ' ' in ' ' || regexp_replace(location_key, '[^[:alnum:]]+', ' ', 'g') || ' ')=0 AND region<>'global' THEN 1 ELSE 0 END,
              scores.score DESC,e.id LIMIT %(limit)s
    """, params).fetchall()


def get_job(conn, job_id):
    return conn.execute("SELECT " + FIELDS + " FROM jobs WHERE id=%s AND active", (job_id,)).fetchone()
