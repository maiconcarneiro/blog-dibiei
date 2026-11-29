/*
 Script......: topsegall.sql
 Description.: Runs all Top Segments reports (logical/physical reads and writes, scans, block
               changes, row lock, ITL and buffer busy waits) between two snapshots.
 Syntax......: @topsegall <BEGIN_SNAP> <END_SNAP>
 Parameters..: BEGIN_SNAP - initial snapshot id
               END_SNAP   - final snapshot id
 Example.....: @topsegall 1200 1210
 Notes.......: topsegprr, topsegdpr, topsegpwr, topsegdpw and topsegscan are AWR only.
 Author......: Maicon Carneiro (dibiei.blog)
*/

set feedback off;
@topseglr &1 &2
@topsegpr &1 &2

-- awr only
@topsegprr &1 &2
-- awr only
@topsegdpr &1 &2

@topsegpw &1 &2

-- awr only
@topsegpwr &1 &2

-- awr only
@topsegdpw &1 &2

-- awr only
@topsegscan &1 &2

@topsegbch &1 &2
@topseglock &1 &2
@topsegitl &1 &2
@topsegbusy &1 &2
PROMP