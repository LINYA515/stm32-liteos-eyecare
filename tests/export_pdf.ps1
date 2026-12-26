$ErrorActionPreference = "Stop"
$outDir = Join-Path (Split-Path $PSScriptRoot) '交付物'
$files = @(
    "智能嵌入式系统实践S_综合设计报告_智能护眼学习桌面伴侣.docx",
    "综合性实验设计规划表_智能护眼学习桌面伴侣.docx"
)

$wordApp = New-Object -ComObject Word.Application
$wordApp.Visible = $false
$wordApp.DisplayAlerts = 0

try {
    foreach ($fn in $files) {
        $docxPath = Join-Path $outDir $fn
        $pdfPath = [System.IO.Path]::ChangeExtension($docxPath, "pdf")
        $doc = $wordApp.Documents.Open($docxPath, $false, $true)
        try {
            $doc.Fields.Update() | Out-Null
            $doc.Repaginate()
            $pages = $doc.ComputeStatistics(2)
            $doc.ExportAsFixedFormat($pdfPath, 17, $false, 0, 0, 1, 1, 0, $false)
            Write-Output "EXPORTED_PDF: $pdfPath (Pages=$pages)"
        } finally {
            $doc.Close(0)
        }
    }
} finally {
    $wordApp.Quit()
}
