/*
 Script......: sp-topseg.sql
 Description.: Menu listing the Top Segments scripts available for STATSPACK (topseglr, topsegpr, topsegpw,
               topsegbch, topseglock, topsegitl, topsegbusy). Called by topseg.sql when _REPO_TYPE = sp.
 Syntax......: @sp-topseg
 Parameters..: none
 Example.....: @sp-topseg
 Author......: Maicon Carneiro (dibiei.blog)
*/

PROMP ********************************************************************************
PROMP Top Segments in STATSPACK
PROMP By Maicon Carneiro (dibiei.blog)
PROMP ********************************************************************************
PROMP 
PROMP Syntax:
PROMP @script <begin snap> <end snap>
PROMP
PROMP Example:
PROMP @topsepw 15649 15650
PROMP

PROMP Top Segments by Logical Reads .................: @topseglr
PROMP Top Segments by Physical Reads ................: @topsegpr
PROMP Top Segments by Physical Writes ...............: @topsegpw
PROMP Top Segments by Database Block Changes ........: @topsegbch
PROMP Top Segments by Row Lock Waits ................: @topseglock
PROMP Top Segments by ITL Waits .....................: @topsegitl
PROMP Top Segments by Buffer Busy Waits .............: @topsegbusy

PROMP