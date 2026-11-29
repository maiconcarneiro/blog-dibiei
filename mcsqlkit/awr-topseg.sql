/*
 Script......: awr-topseg.sql
 Description.: Menu listing the available Top Segments scripts (topseglr, topsegpr, topsegbusy...) and their syntax.
               Called by topseg.sql when _REPO_TYPE = awr.
 Syntax......: @awr-topseg
 Parameters..: none
 Example.....: @awr-topseg
 Author......: Maicon Carneiro (dibiei.blog)
*/

PROMP ********************************************************************************
PROMP Top Segments in AWR
PROMP By Maicon Carneiro (dibiei.blog)
PROMP ********************************************************************************
PROMP 
PROMP Syntax:
PROMP @script <begin snap> <end snap>
PROMP
PROMP Example:
PROMP @topsegbusy 15649 15650
PROMP

PROMP Top Segments by Logical Reads .................: @topseglr
PROMP Top Segments by Physical Reads ................: @topsegpr
PROMP Top Segments by Physical Reads Requests........: @topsegprr
PROMP Top Segments by UnOptimized Reads..............: TODO
PROMP Top Segments by Optimized Reads................: TODO
PROMP Top Segments by Direct Physical Reads .........: @topsegdpr
PROMP Top Segments by Physical Writes ...............: @topsegpw
PROMP Top Segments by Physical Write Requests .......: @topsegpwr
PROMP Top Segments by Direct Physical Writes ........: @topsegdpw
PROMP Top Segments by Table Scans ...................: @topsegscan
PROMP Top Segments by Database Block Changes ........: @topsegbch
PROMP Top Segments by Row Lock Waits ................: @topseglock
PROMP Top Segments by ITL Waits .....................: @topsegitl
PROMP Top Segments by Buffer Busy Waits .............: @topsegbusy

PROMP