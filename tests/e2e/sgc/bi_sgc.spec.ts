import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

async function login(page: Page, username = 'erica', password = 'erica123') {
  await page.goto('/accounts/login/');
  await page.getByLabel('Usuário').fill(username);
  await page.getByLabel('Senha', { exact: true }).fill(password);
  await page.getByRole('button', { name: /entrar/i }).click();
}

test.describe('BI — Chamados SGC', () => {
  test('gestor acessa, filtra e abre o modal do chamado', async ({ page }) => {
    await login(page);
    await page.getByTestId('sidebar').getByRole('link', { name: /Chamados SGC/ }).click();

    await expect(page).toHaveURL(/\/bi\/sgc\/$/);
    await expect(page.getByRole('heading', { name: 'BI — Chamados SGC' })).toBeVisible();
    await expect(page.getByTestId('sgc-tabela')).toBeVisible();

    await page.locator('select[name="area"]').selectOption('Infraestrutura');
    await page.getByRole('button', { name: 'Aplicar filtros' }).click();
    await expect(page).toHaveURL(/area=Infraestrutura/);
    await expect(page.getByTestId('sgc-tabela')).toContainText('Infraestrutura');

    const linha = page.getByTestId('sgc-tabela').locator('tbody tr').first();
    await linha.click();
    const modal = page.getByRole('dialog', { name: 'Detalhes do chamado' });
    await expect(modal).toBeVisible();
    await expect(page.getByTestId('sgc-drawer-conteudo')).toContainText('Chamado SGC');

    const a11y = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa'])
      .analyze();
    expect(a11y.violations.filter((v) => ['critical', 'serious'].includes(v.impact ?? ''))).toEqual([]);

    await modal.getByRole('button', { name: 'Fechar detalhes do chamado' }).click();
    await expect(modal).toBeHidden();
    await expect(page.locator('#sgc-drawer')).toHaveCount(0);
    await expect(linha).toBeFocused();
  });

  test('filtro de solicitante usa combobox com autocomplete', async ({ page }) => {
    await login(page);
    await page.goto('/bi/sgc/');
    const entrada = page.locator('#sgc-solicitante');
    await entrada.fill('Solicitante Fictício');
    const lista = page.getByRole('listbox', { name: 'Solicitantes encontrados' });
    await expect(lista).toBeVisible();
    await expect(lista.getByRole('option').first()).toBeVisible();
    await entrada.press('Enter');
    const nome = await entrada.inputValue();
    expect(nome.length).toBeGreaterThan(0);
    await page.getByRole('button', { name: 'Aplicar filtros' }).click();
    await expect(page).toHaveURL(/solicitante=/);
    await expect(page.getByTestId('sgc-tabela')).toBeVisible();

    await page.getByRole('button', { name: 'Limpar solicitante' }).click();
    await expect(entrada).toHaveValue('');
  });

  test('modal fecha com Escape e devolve o foco à linha', async ({ page }) => {
    await login(page);
    await page.goto('/bi/sgc/');
    const linha = page.getByTestId('sgc-tabela').locator('tbody tr').first();
    await linha.click();
    const modal = page.getByRole('dialog', { name: 'Detalhes do chamado' });
    await expect(modal).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(modal).toBeHidden();
    await expect(linha).toBeFocused();
  });

  test('drill-down de gráfico aplica o filtro cruzado', async ({ page }) => {
    await login(page);
    await page.goto('/bi/sgc/');
    await page.waitForFunction(() => Boolean((window as unknown as {
      quiinSgcCharts?: { area?: unknown };
    }).quiinSgcCharts?.area));
    await page.locator('#sgc-grafico-area').scrollIntoViewIfNeeded();
    const alvo = await page.evaluate(() => {
      const chart = (window as unknown as {
        quiinSgcCharts: { area: { data: { labels: string[] }; getDatasetMeta: (i: number) => { data: Array<{ x: number; y: number; base: number }> } } };
      }).quiinSgcCharts.area;
      const barra = chart.getDatasetMeta(0).data[0];
      return { x: (barra.base + barra.x) / 2, y: barra.y, rotulo: chart.data.labels[0] };
    });
    await page.locator('#sgc-grafico-area').click({ position: { x: alvo.x, y: alvo.y } });
    await expect
      .poll(() => new URL(page.url()).searchParams.get('area'))
      .toBe(alvo.rotulo);
    await expect(page.getByTestId('sgc-tabela')).toContainText(alvo.rotulo);
  });

  test('alterna entre Tabela e Quadro preservando filtros', async ({ page }) => {
    await login(page);
    await page.goto('/bi/sgc/');
    await expect(page.getByTestId('sgc-tabela')).toBeVisible();

    await page.locator('select[name="area"]').selectOption('Infraestrutura');
    await page.getByRole('button', { name: 'Aplicar filtros' }).click();
    await expect(page).toHaveURL(/area=Infraestrutura/);

    await page.getByRole('link', { name: 'Quadro' }).click();
    await expect(page).toHaveURL(/visao=quadro/);
    await expect(page).toHaveURL(/area=Infraestrutura/);
    await expect(page.getByTestId('sgc-quadro')).toBeVisible();
    await expect(page.getByTestId('sgc-tabela')).toHaveCount(0);

    await page.getByRole('link', { name: 'Tabela' }).click();
    await expect(page).not.toHaveURL(/visao=quadro/);
    await expect(page).toHaveURL(/area=Infraestrutura/);
    await expect(page.getByTestId('sgc-tabela')).toBeVisible();
  });

  test('quadro é somente leitura e abre o modal por clique ou Enter', async ({ page }) => {
    await login(page);
    await page.goto('/bi/sgc/?visao=quadro');
    const quadro = page.getByTestId('sgc-quadro');
    await expect(quadro).toBeVisible();
    await expect(page.locator('[draggable], [dragstart], [ondragstart]')).toHaveCount(0);

    const card = quadro.getByRole('button').first();
    await card.focus();
    await card.press('Enter');
    const modal = page.getByRole('dialog', { name: 'Detalhes do chamado' });
    await expect(modal).toBeVisible();
    await expect(modal.getByTestId('sgc-drawer-conteudo')).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(modal).toBeHidden();
    await expect(card).toBeFocused();
  });

  test('quadro carregado e vazio não têm violações sérias', async ({ page }) => {
    await login(page);
    await page.goto('/bi/sgc/?visao=quadro');
    await expect(page.getByTestId('sgc-quadro')).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Fila' })).toBeVisible();

    const carregado = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa'])
      .analyze();
    expect(carregado.violations.filter((v) => ['critical', 'serious'].includes(v.impact ?? ''))).toEqual([]);

    await page.locator('input[name="q"]').fill('SEM-QUADRO-SGC-E2E');
    await page.getByRole('button', { name: 'Aplicar filtros' }).click();
    await expect(page.getByTestId('sgc-quadro')).toBeVisible();
    await expect(page.getByText('Nenhum chamado nesta coluna.').first()).toBeVisible();

    const vazio = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa'])
      .analyze();
    expect(vazio.violations.filter((v) => ['critical', 'serious'].includes(v.impact ?? ''))).toEqual([]);
  });

  test('ponto focal não acessa o módulo nem vê o item no menu', async ({ page }) => {
    await login(page, 'focal_pdi', 'focal123');
    await expect(page.getByTestId('sidebar')).not.toContainText('Chamados SGC');
    await page.goto('/bi/sgc/');
    await expect(page.getByRole('heading', { name: /Sem permissão/ })).toBeVisible();
  });

  test('estado vazio e carregado não têm violações sérias de acessibilidade', async ({ page }) => {
    await login(page);
    await page.goto('/bi/sgc/');
    const carregado = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa'])
      .analyze();
    expect(carregado.violations.filter((v) => ['critical', 'serious'].includes(v.impact ?? ''))).toEqual([]);

    await page.getByLabel('Buscar número ou título').fill('SEM-RESULTADO-SGC-E2E');
    await page.getByRole('button', { name: 'Aplicar filtros' }).click();
    await expect(page.getByText('Nenhum chamado encontrado.')).toBeVisible();
    const vazio = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa'])
      .analyze();
    expect(vazio.violations.filter((v) => ['critical', 'serious'].includes(v.impact ?? ''))).toEqual([]);
  });
});
