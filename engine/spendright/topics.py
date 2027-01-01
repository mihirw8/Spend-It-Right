"""Fixed topic list. A caption can belong to several topics. Frozen before the final test."""
import re
TOPICS={
'skincare':('Skincare',r'skin ?care\w*|sunscreen|spf|serum|moisturi[sz]er|glass ?skin|acne'),
'makeup':('Makeup and beauty',r'make ?up\w*|beauty\w*|lipstick|lashes|mascara|grwm|nails?'),
'hair':('Hair',r'hair\w*|curly\w*|braids?'),
'fashion':('Fashion and outfits',r'fashion\w*|outfit\w*|ootd|fitcheck|tryon\w*|dress|streetwear|jewelry|shoes'),
'fitness':('Fitness and gym',r'fitness\w*|gym\w*|workout\w*|pilates|lifting|bodybuilding|running'),
'health':('Health and weight',r'weight ?loss|healthy?|nutrition|protein|wellness|diet'),
'food':('Food and cooking',r'food\w*|recipe\w*|cook\w*|dinner|breakfast|snacks?|baking'),
'coffee':('Coffee and drinks',r'coffee\w*|icedcoffee|starbucks|matcha'),
'student':('Student life',r'college\w*|university|students?|backtoschool|dorm|school|study\w*'),
'lifestyle':('Daily life vlogs',r'vlog\w*|day ?in ?my ?life|dayinthelife|morningroutine|lifestyle|dayinmylife'),
'travel':('Travel and outdoors',r'travel\w*|vacation|beach|roadtrip|hiking|nature|sunset'),
'gaming':('Gaming',r'gaming\w*|gamer\w*|fortnite|roblox|minecraft|playstation|xbox|twitch|videogames?'),
'tech':('Technology',r'tech\w*|iphone|android|laptop|gadgets?|headphones?|headset|apple'),
'music':('Music',r'music\w*|song\w*|singer|rapper|newmusic|concert'),
'dance':('Dance',r'dance\w*|choreography'),
'comedy':('Comedy',r'funny\w*|comedy|memes?|humou?r|jokes?|skit|relat[ea]?able'),
'parenting':('Parents and family',r'mom\w*|dad\w*|parent\w*|toddler\w*|baby|motherhood|sahm|family\w*'),
'relationships':('Relationships',r'relationship\w*|dating|couple\w*|marriage|boyfriend|girlfriend|wedding'),
'pets':('Pets',r'dogs?\w*|cats?|catsof\w*|puppy|pets?'),
'home':('Home and cleaning',r'home ?decor|clean(?:ing|tok)\w*|home\w*|organi[sz]\w*|diy'),
'shopping':('Shopping and hauls',r'haul\w*|unboxing|tiktokshop\w*|amazon\w*|walmart|target|shopping\w*|deals\w*'),
'books':('Books',r'book\w*|reading'),
'sports':('Sports',r'football|nfl|nba|basketball|soccer|baseball|olympics|sports?|golf'),
'cars':('Cars',r'cars?|cartok|truck|jdm|bmw'),
'money':('Money and work',r'money|finance|invest\w*|smallbusiness|entrepreneur\w*|sidehustle|career'),
'mindset':('Motivation and wellbeing',r'motivation\w*|mental ?health\w*|self ?love|self ?care|healing|mindset|anxiety'),
'art':('Art and crafts',r'art|artist|drawing|painting|craft\w*'),
'screen':('Film, TV and anime',r'movies?|anime|netflix|disney|series|loveisland'),
}
RISKS={
'violence':('Violent content',r'gun|guns|shooting|murder|killed|fight|blood|knife'),
'adult':('Adult content',r'onlyfans|nsfw|sexy|spicy ?link|hooters'),
'medical':('Medical claims',r'cures?|ozempic|semaglutide|detox|heals? (?:your|the) (?:gut|skin)|doctor hates'),
'extreme_diet':('Extreme dieting',r'starv\w*|water ?fast|what ?i ?eat ?in ?a ?day ?to ?lose|crash ?diet|weight ?loss ?(?:pills?|hack)|ozempic'),
'gambling':('Gambling',r'casino|gambl\w*|sports ?bet\w*|slots?'),
'alcohol':('Alcohol',r'vodka|tequila|whiskey|drunk|beer|wine'),
'politics':('Politics',r'trump|biden|kamala|harris|maga|election|republican|democrat'),
}
def sql_regex(p): return r'(^|[^a-z0-9])('+p.replace('(?:','(')+r')([^a-z0-9]|$)'
COMPILED={k:re.compile(sql_regex(p)) for k,(_,p) in {**TOPICS,**RISKS}.items()}
