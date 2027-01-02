"""Map typed interests to KuaiRand category names through a reviewed alias list."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from difflib import SequenceMatcher

TOPIC_VERSION = "bilingual_aliases_v1"
MIN_PROBABILITY = 0.5


@dataclass(frozen=True, slots=True)
class Topic:
    id: str
    label: str
    level: int
    names: tuple[str, ...]
    aliases: tuple[str, ...]


def _topic(id: str, label: str, level: int, names: str, aliases: str = "") -> Topic:
    chinese = tuple(names.split("|"))
    english = tuple(alias.strip() for alias in aliases.split(",") if alias.strip())
    return Topic(id, label, level, chinese, (label.lower(), *english, *(n.lower() for n in chinese)))


# Broad topics come first. A video's most specific topic is its deepest match.
TOPICS = (
    _topic("film-tv", "Film & TV", 1, "影视综", "film, tv, television, show, shows, series, movies and tv, 影视"),
    _topic("anime", "Anime & Comics", 1, "二次元", "anime, manga, comics, acg, otaku, 动漫"),
    _topic("gaming", "Gaming", 1, "游戏", "game, games, video game, video games, gamer, esports"),
    _topic("food", "Food", 1, "美食", "foods, eating, snack, snacks, restaurant food, 吃"),
    _topic("sports", "Sports", 1, "运动", "sport, athlete, athletics, nba, 体育"),
    _topic("comedy", "Comedy", 1, "喜剧", "funny, humor, humour, jokes, joke, laugh, 搞笑"),
    _topic("music", "Music", 1, "音乐", "song, songs, musician, tunes"),
    _topic("short-drama", "Short Dramas", 1, "短剧", "short drama, skit, skits, mini drama"),
    _topic("dance", "Dance", 1, "舞蹈", "dancing, dancer, choreography, 跳舞"),
    _topic("celebrity", "Celebrities", 1, "明星娱乐", "celebrity, celeb, gossip, idol, idols, stars, 明星"),
    _topic("arts", "Arts & Crafts", 1, "艺术", "art, arts, craft, crafts, artist, handmade"),
    _topic("pets", "Pets", 1, "宠物", "pet, animal, animals, puppy and kitten, 动物"),
    _topic("beauty", "Beauty", 1, "美妆", "cosmetics, beauty tips, 化妆"),
    _topic("portraits", "Portraits", 1, "颜值|自拍", "selfie, selfies, portrait, model"),
    _topic("daily-life", "Daily Life", 1, "生活", "life, lifestyle, vlog, vlogs, daily vlog"),
    _topic("local-news", "Community News", 1, "民生资讯", "news, society, local news, 新闻"),
    _topic("relationships", "Relationships", 1, "情感", "relationship, love, dating, romance, 爱情"),
    _topic("fashion", "Fashion", 1, "时尚", "style, clothes, clothing, streetwear"),
    _topic("cars", "Cars", 1, "汽车", "car, auto, automotive, vehicle, vehicles, driving, 车"),
    _topic("travel", "Travel", 1, "旅游", "trip, trips, tourism, holiday, vacation, backpacking, 旅行"),
    _topic("science-law", "Science & Law", 1, "科学与法律", ""),
    _topic("home", "Home & Property", 1, "房产家居", "home, house, property, real estate, housing"),
    _topic("books", "Books", 1, "读书", "book, reading, literature"),
    _topic("photography", "Photography", 1, "摄影", "photo, photos, camera, cameras, photographer, 拍照"),
    _topic("tech", "Tech", 1, "高新数码", "technology, gadget, gadgets, electronics, 科技|数码"),
    _topic("parenting", "Parenting", 1, "亲子", "kids, children, parents, parent, family, 孩子"),
    _topic("culture", "History & Culture", 1, "人文", "culture, humanities, 文化"),
    _topic("military", "Military", 1, "军事", "army, navy, defence, defense"),
    _topic("education", "Education", 1, "教育", "study, studying, school, learning, 学习"),
    _topic("rural", "Farming & Rural Life", 1, "三农", "farming, farm, rural, agriculture, countryside"),
    _topic("finance", "Money & Careers", 1, "财经", "finance, money, business, career, careers, economy"),
    _topic("astrology", "Astrology", 1, "星座命理", "horoscope, zodiac, fortune telling, tarot, 星座"),
    _topic("oddities", "Curiosities", 1, "奇人异象", "weird, strange, mystery, mysteries, oddities"),
    _topic("fitness", "Fitness", 1, "健身", "gym, workout, workouts, exercise, weight loss, yoga, 减肥"),
    _topic("health", "Health", 1, "健康", "medical, medicine, doctor, wellness"),
    _topic("politics", "Current Affairs", 1, "时政资讯", "politics, world news, 时政"),
    _topic("movies", "Movies", 2, "电影", "movie, cinema, film, films"),
    _topic("tv-drama", "TV Dramas", 2, "电视剧", "tv drama, drama, dramas, tv series, c-drama, cdrama"),
    _topic("animation", "Animation", 2, "动画", "cartoon, cartoons, animated"),
    _topic("moba", "MOBA Games", 2, "多人在线战术竞技游戏（MOBA）",
           "moba, honor of kings, honour of kings, league of legends, dota, 王者荣耀"),
    _topic("battle-royale", "Battle Royale Games", 2, "吃鸡游戏", "battle royale, pubg, 和平精英"),
    _topic("shooters", "Shooter Games", 2, "枪战射击", "shooter, shooters, fps, 穿越火线"),
    _topic("sandbox", "Sandbox Games", 2, "沙盒游戏", "sandbox, minecraft, 我的世界"),
    _topic("cooking", "Cooking", 2, "美食教程", "cook, recipe, recipes, baking, chef, 做饭"),
    _topic("food-spots", "Restaurants", 2, "美食探店", "restaurant, food review, dining, cafe, 探店"),
    _topic("street-food", "Outdoor Cooking", 2, "户外美食", "camp cooking, outdoor food, barbecue, bbq"),
    _topic("fishing", "Fishing", 2, "钓鱼", "fish, angling, 垂钓"),
    _topic("combat-sports", "Combat Sports", 2, "搏击运动", "mma, boxing, wrestling, martial arts, kung fu, ufc, 武术|拳击"),
    _topic("singing", "Singing", 2, "音乐演唱", "sing, singer, vocals, karaoke, covers, 唱歌"),
    _topic("instruments", "Instruments", 2, "乐器演奏", "instrument, guitar, piano, violin, drums, 吉他|钢琴"),
    _topic("painting", "Painting & Drawing", 2, "绘画", "painting, drawing, sketch, draw, 画画"),
    _topic("calligraphy", "Calligraphy", 2, "书法", "handwriting, lettering, 写字"),
    _topic("makeup", "Makeup", 2, "彩妆", "make up, lipstick, eyeshadow, 口红"),
    _topic("skincare", "Skincare", 2, "护肤", "skin care, skin"),
    _topic("outfits", "Outfits", 2, "穿搭", "outfit, ootd, what to wear"),
    _topic("science", "Science", 2, "科学", "biology, nature, physics, space, 科普"),
    _topic("law", "Law", 2, "法律", "legal, lawyer, court"),
    _topic("history", "History", 2, "历史", "ancient, dynasty, historical"),
    _topic("interiors", "Interior Design", 2, "装修设计|家居家饰", "interior, interiors, renovation, decor, home decor, 装修"),
    _topic("basketball", "Basketball", 3, "篮球", "nba, hoops, dunk, dunks"),
    _topic("football", "Football", 3, "足球", "soccer, fifa, world cup, premier league"),
    _topic("dogs", "Dogs", 3, "宠物狗", "dog, puppy, puppies, 狗|狗狗"),
    _topic("cats", "Cats", 3, "宠物猫", "cat, kitten, kittens, 猫|猫咪"),
    _topic("phones", "Phones", 3, "手机", "phone, smartphone, smartphones, iphone, android"),
    _topic("hair", "Hair", 3, "美发", "hairstyle, hairstyles, haircut, 发型"),
    _topic("nails", "Nail Art", 3, "美甲", "nail, nails, manicure"),
    _topic("square-dance", "Square Dancing", 3, "广场舞", "square dance"),
    _topic("outdoors", "Outdoor Adventure", 3, "户外探险", "hiking, camping, outdoors, climbing, adventure, 露营"),
)
BY_ID = {topic.id: topic for topic in TOPICS}
_BY_CATEGORY = {(topic.level, name): topic.id for topic in TOPICS for name in topic.names}
_WORD = re.compile(r"[a-z0-9]+|[\u3400-\u9fff]+")


def video_topics(row: Mapping[str, str]) -> tuple[str, ...]:
    """Return the topics for a metadata row, broadest first."""
    found = []
    for level in range(1, 5):
        name = row[f"category_{level}"]
        if name and float(row[f"category_{level}_prob"] or 0) >= MIN_PROBABILITY:
            topic = _BY_CATEGORY.get((level, name))
            if topic:
                found.append(topic)
    return tuple(found)


def resolve(phrase: str, counts: Mapping[str, int], limit: int = 5) -> list[dict]:
    """Suggest topics that have catalog videos. An empty list means unmatched."""
    words = _WORD.findall(phrase.lower())
    if not words:
        return []
    scored = []
    for topic in TOPICS:
        if not counts.get(topic.id):
            continue
        score = max(_score(words, alias) for alias in _aliases(topic))
        if score:
            scored.append((-score, -topic.level, -counts[topic.id], topic))
    scored.sort(key=lambda entry: entry[:3])
    if scored and scored[0][0] <= -3:
        # With a whole-word match, drop guesses such as "car" for "cartoon".
        scored = [entry for entry in scored if entry[0] <= -3]
    return [{"id": topic.id, "label": topic.label, "videos": counts[topic.id]}
            for *_, topic in scored[:limit]]


def _aliases(topic: Topic) -> Iterable[str]:
    return (part for alias in topic.aliases for part in alias.split("|"))


def _score(words: list[str], alias: str) -> float:
    target = _WORD.findall(alias)
    if not target:
        return 0
    if words == target:
        return 4
    if len(target) == 1 and target[0] >= "\u3400":
        # Chinese has no spaces, so look for the name inside the phrase.
        name = target[0]
        return 3 if any(name in word for word in words) else (
            2 if any(len(word) > 1 and word in name for word in words) else 0)
    if any(words[i:i + len(target)] == target for i in range(len(words))):
        return 3 + min(len(target), 5) / 10
    # The last word may still be being typed.
    last = words[-1]
    if len(last) >= 3 and " ".join(target).startswith(" ".join(words)):
        return 2
    if len(target) == 1 and len(target[0]) >= 5 and any(
        len(word) >= 5 and SequenceMatcher(None, word, target[0]).ratio() >= 0.85 for word in words
    ):
        return 1
    return 0
