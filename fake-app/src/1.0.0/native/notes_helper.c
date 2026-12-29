/* Pocket Notes text helper: counts words in a UTF-8 note. */
#include <ctype.h>

__declspec(dllexport) int pn_count_words(const char *text)
{
    int words = 0, inside = 0;
    for (; text && *text; text++) {
        if (isspace((unsigned char)*text)) inside = 0;
        else if (!inside) { inside = 1; words++; }
    }
    return words;
}
