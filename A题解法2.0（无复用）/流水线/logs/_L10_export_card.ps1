$ErrorActionPreference = 'Stop'
$xlsx = 'C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）\流水线\results\问题1_感官评分表_卡片版.xlsx'
$pdf  = 'C:\Users\21732\Desktop\mathorcup正赛\A题解法2.0（无复用）\流水线\论文\figures\figA1_card_beer1.pdf'
$excel = $null
try {
  $excel = New-Object -ComObject Excel.Application
  $excel.Visible = $false
  $excel.DisplayAlerts = $false
  $wb = $excel.Workbooks.Open($xlsx, 0, $true)
  $ws = $wb.Worksheets.Item('beer_1')
  $ws.Activate()
  $excel.DisplayCommentIndicator = 1
  $ps = $ws.PageSetup
  $ps.PrintArea = 'A1:AG101'
  $ps.Orientation = 2
  $ps.Zoom = $false
  $ps.FitToPagesWide = 1
  $ps.FitToPagesTall = 1
  $ps.PrintGridlines = $true
  $ps.PrintComments = 16
  $ps.CenterHorizontally = $true
  $ps.CenterVertically = $false
  $ws.ExportAsFixedFormat(0, $pdf, 0, $false, $false)
  $wb.Close($false)
  Write-Output 'EXPORT OK'
} finally {
  if ($excel -ne $null) { $excel.Quit(); [System.Runtime.Interopservices.Marshal]::ReleaseComObject($excel) | Out-Null }
}
