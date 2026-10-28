Set-StrictMode -Version Latest
$urls = @(
  'https://www.site-example.com/'
  'https://testpages.eviltester.com/pages/forms/html-form/html-form-instructions/'
  'https://designsystem.digital.gov/components/table/'
  'https://htmltable.com/sortable/'
  'https://www.plank-ui.design/gallery/pricing-table'
  'https://books.toscrape.com/catalogue/category/books_1/index.html'
  'https://the-internet.herokuapp.com/login'
  'https://httpbin.org/forms/post'
)
$args = @('.venv/Scripts/python.exe', 'research/track1_followup/setup_external_web_pilot.py')
foreach ($url in $urls) { $args += '--url'; $args += $url }
$args += '--out'; $args += 'research/track1_followup/external_web_samples_8.json'
& $args[0] $args[1..($args.Count - 1)]
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host 'Capture klaar. Annotaties moeten nog handmatig worden ingevuld.'
